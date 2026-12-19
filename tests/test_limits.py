import os
import subprocess
import sys
from datetime import timedelta

import pytest

from app.models import Business
from app.rate_limit import BOOKINGS_PER_BUSINESS, BOOKINGS_PER_IP, FAILED_LOGINS_PER_ACCOUNT, LOGINS_PER_IP, SIGNUPS_PER_IP
from tests.conftest import START

PASSWORD = "a-test-password"


def log_in(client, email="nobody@example.com", password=PASSWORD, ip="203.0.113.1"):
    return client.post("/auth/login", json={"email": email, "password": password}, headers={"CF-Connecting-IP": ip})


def sign_up(client, email):
    return client.post("/auth/signup", json={"name": "Salon", "timezone": "UTC", "email": email, "password": PASSWORD})


def test_bookings_are_limited_per_address(business, book):
    statuses = [
        book(business, START + timedelta(hours=hour), ip="198.51.100.1").status_code
        for hour in range(BOOKINGS_PER_IP.amount + 1)
    ]
    assert statuses[-1] == 429
    assert 429 not in statuses[:-1]
    assert book(business, START + timedelta(days=7), ip="198.51.100.2").status_code == 201


def test_a_business_can_add_its_own_bookings_past_the_address_limit(business, book):
    statuses = [
        book(business, START + timedelta(days=day), ip="198.51.100.1", auth=business.auth).status_code
        for day in range(BOOKINGS_PER_IP.amount + 1)
    ]
    assert statuses == [201] * (BOOKINGS_PER_IP.amount + 1)


@pytest.mark.parametrize("token", ["another business", "invalid"])
def test_other_tokens_do_not_lift_the_address_limit(business, make_business, book, token):
    auth = make_business("barber").auth if token == "another business" else {"Authorization": "Bearer nope"}
    statuses = [
        book(business, START + timedelta(days=day), ip="198.51.100.1", auth=auth).status_code
        for day in range(BOOKINGS_PER_IP.amount + 1)
    ]
    assert statuses == [201] * BOOKINGS_PER_IP.amount + [429]


def test_bookings_are_limited_per_business_across_addresses(business, make_business, book):
    for _ in range(BOOKINGS_PER_BUSINESS.amount):
        assert book(business).status_code != 429
    assert book(business).status_code == 429
    assert book(make_business("barber")).status_code == 201


def test_logins_are_limited_per_address(client):
    statuses = [log_in(client).status_code for _ in range(LOGINS_PER_IP.amount + 1)]
    assert statuses == [401] * LOGINS_PER_IP.amount + [429]


def test_failed_logins_are_limited_per_account_across_addresses(client):
    for i in range(FAILED_LOGINS_PER_ACCOUNT.amount):
        assert log_in(client, ip=f"203.0.113.{i}").status_code == 401
    assert log_in(client, email="Nobody@example.com", ip="198.51.100.1").status_code == 429
    assert log_in(client, email="other@example.com", ip="198.51.100.2").status_code == 401


def test_signups_are_limited_per_address(client):
    statuses = [sign_up(client, f"salon{i}@example.com").status_code for i in range(SIGNUPS_PER_IP.amount + 1)]
    assert statuses == [201] * SIGNUPS_PER_IP.amount + [429]


def test_email_capitals_do_not_matter(client):
    assert sign_up(client, "Salon@Example.com").status_code == 201
    assert sign_up(client, "salon@example.com").status_code == 400
    assert log_in(client, email="SALON@example.com").status_code == 200


@pytest.mark.parametrize(
    "fields, status",
    [
        ({f"field{i}": "x" for i in range(20)}, 201),
        ({f"field{i}": "x" for i in range(21)}, 422),
        ({"note": "x" * 3988}, 201),  # 4000 characters as JSON
        ({"note": "x" * 3989}, 422),
    ],
)
def test_custom_fields_are_bounded(business, book, fields, status):
    assert book(business, custom_fields=fields).status_code == status


def test_only_known_settings_are_public(client, business, db):
    db.get(Business, business.id).settings = {"slot_increment_minutes": 30, "internal_note": "private"}
    db.commit()
    settings = client.get(f"/businesses/{business.id}").json()["settings"]
    assert settings == {"slot_increment_minutes": 30, "cancellation_window_hours": 0}


def test_app_refuses_to_start_with_a_short_secret():
    env = os.environ | {"JWT_SECRET": "too-short"}
    result = subprocess.run([sys.executable, "-c", "import app.main"], env=env, capture_output=True, text=True)
    assert result.returncode != 0
    assert "jwt_secret" in result.stderr
