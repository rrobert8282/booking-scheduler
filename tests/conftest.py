import os

import pytest

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://localhost/booking_test")
if not TEST_DATABASE_URL.split("?")[0].endswith("_test"):
    pytest.exit("TEST_DATABASE_URL must name a database ending in _test: its data is deleted")

# Set before the app is imported, so a local .env is never used.
os.environ.update(
    DATABASE_URL=TEST_DATABASE_URL,
    JWT_SECRET="test-secret-that-is-at-least-32-bytes",
    JWT_ALGORITHM="HS256",
    ACCESS_TOKEN_EXPIRE_MINUTES="60",
    PGTZ="UTC",
)

from datetime import datetime, timezone
from itertools import count
from types import SimpleNamespace

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.database import SessionLocal, engine
from app.main import app
from app.models import Base
from app.rate_limit import limiter

START = datetime(2030, 3, 4, 15, tzinfo=timezone.utc)  # a Monday


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(autouse=True)
def fresh_rate_limits():
    limiter.storage.reset()


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def client():
    with engine.begin() as connection:
        for table in reversed(Base.metadata.sorted_tables):
            connection.execute(table.delete())
    return TestClient(app)


@pytest.fixture
def make_business(client):
    """Sign up a business with one staff member and one 60 minute service."""

    def make(name="salon", timezone="UTC", **service):
        credentials = {"email": f"{name}@example.com", "password": "a-test-password"}
        signup = client.post("/auth/signup", json={"name": name, "timezone": timezone, **credentials})
        auth = {"Authorization": f"Bearer {signup.json()['access_token']}"}
        staff = client.post("/staff", json={"name": f"{name} staff"}, headers=auth).json()
        service = {"name": "Haircut", "duration_minutes": 60} | service
        service = client.post("/services", json=service, headers=auth).json()
        all_week = [{"day_of_week": d, "start_time": "00:00", "end_time": "23:59"} for d in range(7)]
        client.put(f"/staff/{staff['id']}/working-hours", json=all_week, headers=auth)
        return SimpleNamespace(
            id=staff["business_id"], auth=auth, staff_id=staff["id"], service_id=service["id"]
        )

    return make


@pytest.fixture
def business(make_business):
    return make_business()


@pytest.fixture
def book(client):
    visitor = count()  # each booking comes from a new address, so only the rate limit tests meet the limit

    def post(business, start=START, ip=None, auth=None, **changes):
        payload = {
            "business_id": business.id,
            "staff_id": business.staff_id,
            "service_id": business.service_id,
            "client_name": "Ana",
            "client_email": "ana@example.com",
            "start_at_utc": start.isoformat(),
        }
        ip = ip or f"203.0.113.{next(visitor)}"
        return client.post("/bookings", json=payload | changes, headers={"CF-Connecting-IP": ip} | (auth or {}))

    return post
