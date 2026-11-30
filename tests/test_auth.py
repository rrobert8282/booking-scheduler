from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.config import settings
from app.models import Business

SIGNUP = {
    "name": "Salon",
    "timezone": "America/Tijuana",
    "email": "salon@example.com",
    "password": "a-test-password",
}
TOMORROW = datetime.now(timezone.utc) + timedelta(days=1)
YESTERDAY = datetime.now(timezone.utc) - timedelta(days=1)


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_signup_and_login(client):
    assert client.post("/auth/signup", json=SIGNUP).status_code == 201
    login = client.post("/auth/login", json=SIGNUP)
    assert login.status_code == 200
    token = login.json()["access_token"]
    assert client.get("/bookings", headers=bearer(token)).status_code == 200


def test_password_is_stored_hashed(client, db):
    client.post("/auth/signup", json=SIGNUP)
    stored = db.query(Business).one().password_hash
    assert stored.startswith("$2b$")
    assert SIGNUP["password"] not in stored


def test_duplicate_email_is_rejected(client):
    client.post("/auth/signup", json=SIGNUP)
    assert client.post("/auth/signup", json=SIGNUP).status_code == 400


@pytest.mark.parametrize(
    "changes",
    [
        {"name": ""},
        {"email": "not-an-email"},
        {"password": "short"},
        {"password": "x" * 73},
        {"timezone": "Mars/Olympus"},
        {"timezone": "../etc/passwd"},
        {"timezone": ""},
    ],
)
def test_invalid_signup_is_rejected(client, changes):
    assert client.post("/auth/signup", json=SIGNUP | changes).status_code == 422


def test_wrong_password_and_unknown_email_look_the_same(client):
    client.post("/auth/signup", json=SIGNUP)
    wrong = client.post("/auth/login", json=SIGNUP | {"password": "wrong-password"})
    unknown = client.post("/auth/login", json=SIGNUP | {"email": "other@example.com"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_sql_injection_does_not_log_in(client):
    client.post("/auth/signup", json=SIGNUP)
    attempt = {"email": "salon@example.com", "password": "' OR '1'='1"}
    assert client.post("/auth/login", json=attempt).status_code == 401


@pytest.mark.parametrize(
    "method, path",
    [
        ("GET", "/bookings"),
        ("POST", "/staff"),
        ("POST", "/services"),
        ("POST", "/availability-rules"),
        ("PUT", "/staff/1/working-hours"),
        ("PUT", "/services/1/buffers"),
        ("GET", "/bookings/1"),
        ("PATCH", "/bookings/1/cancel"),
        ("PATCH", "/bookings/1/reschedule"),
    ],
)
def test_management_routes_require_a_token(client, method, path):
    assert client.request(method, path).status_code == 401
    assert client.request(method, path, headers=bearer("nonsense")).status_code == 401


@pytest.mark.parametrize(
    "claims, secret, algorithm",
    [
        ({"exp": TOMORROW}, "a-different-secret-of-at-least-32-bytes", "HS256"),
        ({"exp": TOMORROW}, "", "none"),
        ({"exp": YESTERDAY}, settings.jwt_secret, "HS256"),
        ({}, settings.jwt_secret, "HS256"),
    ],
    ids=["wrong secret", "unsigned", "expired", "never expires"],
)
def test_forged_tokens_are_rejected(client, business, claims, secret, algorithm):
    token = jwt.encode({"sub": str(business.id)} | claims, secret, algorithm=algorithm)
    assert client.get("/bookings", headers=bearer(token)).status_code == 401


def test_token_for_a_missing_business_is_rejected(client):
    token = jwt.encode({"sub": "999999", "exp": TOMORROW}, settings.jwt_secret, algorithm="HS256")
    assert client.get("/bookings", headers=bearer(token)).status_code == 401


def test_businesses_cannot_be_created_without_signup(client):
    response = client.post("/businesses", json={"name": "x", "timezone": "UTC"})
    assert response.status_code in (404, 405)


def test_public_business_hides_credentials(client, business):
    body = client.get(f"/businesses/{business.id}").json()
    assert set(body) == {"id", "name", "timezone", "settings"}
