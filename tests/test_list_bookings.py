"""GET /bookings: a business's own bookings, through the HTTP layer.

These tests write to the database in DATABASE_URL (and remove what they
wrote afterwards), so point it at a development database, never production.
"""

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models import Booking, Business, Service, Staff

client = TestClient(app)

START = datetime(2030, 3, 4, 15, 0, tzinfo=timezone.utc)


def _signup(name: str) -> tuple[int, str]:
    response = client.post(
        "/auth/signup",
        json={
            "name": name,
            "timezone": "America/Los_Angeles",
            "email": f"{uuid.uuid4().hex}@example.com",
            "password": "a-test-password",
        },
    )
    assert response.status_code == 201
    token = response.json()["access_token"]
    db = SessionLocal()
    try:
        business_id = db.query(Business.id).filter(Business.name == name).scalar()
    finally:
        db.close()
    return business_id, token


def _add_bookings(business_id: int, staff_name: str, starts: list[tuple[datetime, str]]) -> None:
    # Straight into the database: the availability rules a real booking needs
    # are beside the point here.
    db = SessionLocal()
    try:
        staff = Staff(business_id=business_id, name=staff_name)
        service = Service(business_id=business_id, name="Haircut", duration_minutes=30)
        db.add_all([staff, service])
        db.flush()
        for start, status in starts:
            db.add(
                Booking(
                    business_id=business_id,
                    staff_id=staff.id,
                    service_id=service.id,
                    client_name=f"Client at {start:%H:%M}",
                    client_email="client@example.com",
                    start_at=start,
                    end_at=start + timedelta(minutes=30),
                    status=status,
                )
            )
        db.commit()
    finally:
        db.close()


@pytest.fixture
def two_businesses():
    """Two businesses with bookings; yields (token of the first, token of the second)."""
    suffix = uuid.uuid4().hex[:8]
    first_id, first_token = _signup(f"First {suffix}")
    second_id, second_token = _signup(f"Second {suffix}")
    _add_bookings(
        first_id,
        "Alex",
        [
            (START + timedelta(hours=2), "confirmed"),
            (START, "confirmed"),
            (START + timedelta(days=1), "cancelled"),
        ],
    )
    _add_bookings(second_id, "Sam", [(START, "confirmed")])

    yield first_token, second_token

    db = SessionLocal()
    try:
        ids = [first_id, second_id]
        db.query(Booking).filter(Booking.business_id.in_(ids)).delete(synchronize_session=False)
        db.query(Service).filter(Service.business_id.in_(ids)).delete(synchronize_session=False)
        db.query(Staff).filter(Staff.business_id.in_(ids)).delete(synchronize_session=False)
        db.query(Business).filter(Business.id.in_(ids)).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def _list(token: str, **params) -> list[dict]:
    response = client.get("/bookings", params=params, headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200, response.text
    return response.json()


def test_requires_a_business_token():
    assert client.get("/bookings").status_code in (401, 403)
    assert client.get("/bookings", headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_lists_only_the_business_own_bookings_earliest_first(two_businesses):
    first_token, second_token = two_businesses

    first = _list(first_token)
    assert [b["start_at"][:16] for b in first] == ["2030-03-04T15:00", "2030-03-04T17:00", "2030-03-05T15:00"]
    assert {b["staff_name"] for b in first} == {"Alex"}
    assert first[0]["service_name"] == "Haircut"
    assert first[0]["client_name"] == "Client at 15:00"

    second = _list(second_token)
    assert [b["staff_name"] for b in second] == ["Sam"]


def test_filters_by_time_and_status(two_businesses):
    first_token, _ = two_businesses

    later = _list(first_token, start_from=(START + timedelta(hours=1)).isoformat())
    assert len(later) == 2

    # A time without a zone counts as UTC.
    same_day = _list(first_token, start_before="2030-03-05T00:00:00")
    assert len(same_day) == 2

    cancelled = _list(first_token, status="cancelled")
    assert [b["status"] for b in cancelled] == ["cancelled"]


def test_limit_caps_the_list(two_businesses):
    first_token, _ = two_businesses
    assert len(_list(first_token, limit=1)) == 1
    response = client.get("/bookings", params={"limit": 0}, headers={"Authorization": f"Bearer {first_token}"})
    assert response.status_code == 422
