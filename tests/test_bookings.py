from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest

from app.models import Booking, Business
from tests.conftest import START

HOUR = timedelta(hours=1)
HALF_HOUR = timedelta(minutes=30)


def get(client, business, booking_id):
    return client.get(f"/bookings/{booking_id}", headers=business.auth)


def cancel(client, business, booking_id):
    return client.patch(f"/bookings/{booking_id}/cancel", headers=business.auth)


def reschedule(client, business, booking_id, start):
    payload = {"new_start_at_utc": start.isoformat()}
    path = f"/bookings/{booking_id}/reschedule"
    return client.patch(path, json=payload, headers=business.auth)


def set_buffers(client, business, before, after, service_id=None):
    payload = {"buffer_before_minutes": before, "buffer_after_minutes": after}
    path = f"/services/{service_id or business.service_id}/buffers"
    return client.put(path, json=payload, headers=business.auth)


def set_hours(client, business, start, end):
    week = [{"day_of_week": 0, "start_time": start, "end_time": end}]
    path = f"/staff/{business.staff_id}/working-hours"
    assert client.put(path, json=week, headers=business.auth).status_code == 200


def set_notice_hours(db, business, hours):
    db.get(Business, business.id).settings = {"cancellation_window_hours": hours}
    db.commit()


def test_create_and_get(client, business, book):
    booking = book(business, custom_fields={"grade": 3}).json()
    assert booking["status"] == "confirmed"
    assert datetime.fromisoformat(booking["end_at"]) == START + HOUR
    assert get(client, business, booking["id"]).json() == booking


def test_created_at_is_the_current_time(business, book, db):
    book(business)
    age = datetime.now(timezone.utc) - db.query(Booking).one().created_at
    assert timedelta() <= age < timedelta(minutes=1)


def test_time_without_a_timezone_is_utc(business, book):
    booking = book(business, START.replace(tzinfo=None)).json()
    assert datetime.fromisoformat(booking["start_at"]) == START


@pytest.mark.parametrize("offset", [-HALF_HOUR, timedelta(), HALF_HOUR])
def test_overlap_is_rejected(business, book, offset):
    book(business)
    assert book(business, START + offset).status_code == 409


def test_back_to_back_is_allowed(business, book):
    book(business)
    assert book(business, START + HOUR).status_code == 201


def test_concurrent_requests_book_the_slot_once(business, book):
    with ThreadPoolExecutor(5) as pool:
        codes = [r.status_code for r in pool.map(lambda _: book(business), range(5))]
    assert sorted(codes) == [201, 409, 409, 409, 409]


def test_past_time_is_rejected(business, book):
    assert book(business, datetime.now(timezone.utc) - HOUR).status_code == 400


@pytest.mark.parametrize("field", ["business_id", "staff_id", "service_id"])
def test_missing_records_are_not_found(business, book, field):
    assert book(business, **{field: 999999}).status_code == 404


@pytest.mark.parametrize("field", ["staff_id", "service_id"])
def test_cannot_mix_records_of_two_businesses(business, make_business, book, field):
    other = make_business("other")
    assert book(business, **{field: getattr(other, field)}).status_code == 404


@pytest.mark.parametrize(
    "changes",
    [
        {"client_name": ""},
        {"client_name": "x" * 201},
        {"client_email": "not-an-email"},
        {"client_phone": "1" * 51},
        {"start_at_utc": "tomorrow"},
    ],
)
def test_invalid_booking_is_rejected(business, book, changes):
    assert book(business, **changes).status_code == 422


@pytest.mark.parametrize(
    "service", [{"duration_minutes": 0}, {"duration_minutes": -5}, {"buffer_after_minutes": -1}]
)
def test_invalid_service_is_rejected(client, business, service):
    payload = {"name": "Cut", "duration_minutes": 30} | service
    assert client.post("/services", json=payload, headers=business.auth).status_code == 422


def test_cancel_frees_the_slot(client, business, book):
    booking_id = book(business).json()["id"]
    assert cancel(client, business, booking_id).json()["status"] == "cancelled"
    assert cancel(client, business, booking_id).status_code == 400
    assert book(business).status_code == 201


@pytest.mark.parametrize("change", ["cancel", "reschedule"])
@pytest.mark.parametrize("hours_ahead, status", [(23, 400), (25, 200)])
def test_changes_require_notice(client, business, book, db, change, hours_ahead, status):
    set_notice_hours(db, business, 24)
    booking_id = book(business).json()["id"]
    start = datetime.now(timezone.utc) + hours_ahead * HOUR
    db.query(Booking).update({"start_at": start, "end_at": start + HOUR})
    db.commit()

    if change == "cancel":
        response = cancel(client, business, booking_id)
    else:
        response = reschedule(client, business, booking_id, START)
    assert response.status_code == status


@pytest.mark.parametrize(
    "start, status",
    [
        (START - HALF_HOUR, 400),  # before opening
        (START, 201),
        (START + HOUR, 201),
        (START + HOUR + HALF_HOUR, 400),  # ends after closing
        (START + timedelta(days=1), 400),  # day off
    ],
)
def test_working_hours_are_enforced(client, business, book, start, status):
    set_hours(client, business, "15:00", "17:00")
    assert book(business, start).status_code == status


def test_working_hours_use_the_local_date(client, make_business, book):
    business = make_business(timezone="America/Tijuana")
    set_hours(client, business, "15:00", "23:00")
    monday_22h = datetime(2030, 3, 5, 6, tzinfo=timezone.utc)  # already Tuesday in UTC
    assert book(business, monday_22h).status_code == 201


def test_reschedule_enforces_hours_and_buffers(client, business, book):
    set_hours(client, business, "09:00", "20:00")
    set_buffers(client, business, 0, 30)
    booking_id = book(business).json()["id"]
    book(business, START + 2 * HOUR)
    assert reschedule(client, business, booking_id, START + 6 * HOUR).status_code == 400
    assert reschedule(client, business, booking_id, START + 3 * HOUR).status_code == 409
    assert get(client, business, booking_id).json()["status"] == "confirmed"


@pytest.mark.parametrize("before, after", [(0, 30), (30, 0), (30, 30)])
@pytest.mark.parametrize("direction", [1, -1])
def test_buffers_are_enforced(client, business, book, before, after, direction):
    assert set_buffers(client, business, before, after).status_code == 200
    book(business)
    minute = timedelta(minutes=1)
    assert book(business, START + direction * (HOUR + 29 * minute)).status_code == 409
    assert book(business, START + direction * (HOUR + 30 * minute)).status_code == 201


def test_concurrent_requests_respect_buffers(client, business, book):
    set_buffers(client, business, 0, 30)
    starts = [START, START + HOUR]
    with ThreadPoolExecutor(2) as pool:
        codes = [r.status_code for r in pool.map(lambda start: book(business, start), starts)]
    assert sorted(codes) == [201, 409]


def test_cannot_set_buffers_of_another_business(client, business, make_business):
    other = make_business("other")
    assert set_buffers(client, business, 5, 5, other.service_id).status_code == 404


def test_invalid_buffers_are_rejected(client, business):
    assert set_buffers(client, business, -1, 0).status_code == 422
    assert set_buffers(client, business, 0, 1441).status_code == 422


def test_other_business_cannot_view_or_change_a_booking(client, business, make_business, book):
    other = make_business("other")
    booking_id = book(business).json()["id"]
    assert get(client, other, booking_id).status_code == 404
    assert cancel(client, other, booking_id).status_code == 404
    assert reschedule(client, other, booking_id, START + HOUR).status_code == 404
    assert get(client, business, booking_id).json()["status"] == "confirmed"


def test_simultaneous_reschedules_create_one_booking(client, business, book, db):
    booking_id = book(business).json()["id"]
    starts = [START + 3 * HOUR, START + 6 * HOUR]
    with ThreadPoolExecutor(2) as pool:
        results = pool.map(lambda start: reschedule(client, business, booking_id, start), starts)
    assert sorted(r.status_code for r in results) == [200, 400]
    assert db.query(Booking).filter_by(status="confirmed").count() == 1


def test_reschedule_keeps_history(client, business, book, db):
    old = book(business).json()
    new = reschedule(client, business, old["id"], START + 5 * HOUR).json()
    assert new["status"] == "confirmed"
    assert db.get(Booking, new["id"]).rescheduled_from_id == old["id"]
    assert db.get(Booking, old["id"]).status == "cancelled"


def test_reschedule_can_overlap_its_own_old_time(client, business, book):
    booking_id = book(business).json()["id"]
    assert reschedule(client, business, booking_id, START + HALF_HOUR).status_code == 200


def test_failed_reschedule_keeps_the_original(client, business, book):
    booking_id = book(business).json()["id"]
    book(business, START + 2 * HOUR)
    assert reschedule(client, business, booking_id, START + 2 * HOUR).status_code == 409
    assert reschedule(client, business, booking_id, datetime.now(timezone.utc) - HOUR).status_code == 400
    assert get(client, business, booking_id).json()["status"] == "confirmed"


def test_cancelled_booking_cannot_be_rescheduled(client, business, book):
    booking_id = book(business).json()["id"]
    cancel(client, business, booking_id)
    assert reschedule(client, business, booking_id, START + HOUR).status_code == 400


def test_unknown_booking_is_not_found(client, business):
    assert get(client, business, 999999).status_code == 404
    assert cancel(client, business, 999999).status_code == 404
    assert reschedule(client, business, 999999, START).status_code == 404


def test_health(client):
    assert client.get("/health").json() == {"status": "ok", "db": "connected"}
