from datetime import date, datetime, timezone

import pytest


@pytest.fixture
def salon(client, make_business):
    """Open Sundays and Tuesdays, 9:00 to 17:00 in Tijuana."""
    salon = make_business(
        timezone="America/Tijuana", duration_minutes=45, buffer_after_minutes=15
    )
    set_hours(client, salon, [day_hours(1), day_hours(6)])
    return salon


def day_hours(day, start="09:00", end="17:00"):
    return {"day_of_week": day, "start_time": start, "end_time": end}


def set_hours(client, business, week, staff_id=None):
    path = f"/staff/{staff_id or business.staff_id}/working-hours"
    return client.put(path, json=week, headers=business.auth)


def add_rule(client, business, **changes):
    rule = {"staff_id": business.staff_id} | day_hours(1)
    return client.post("/availability-rules", json=rule | changes, headers=business.auth)


def get_slots(client, business, day, **changes):
    params = {
        "staff_id": business.staff_id,
        "service_id": business.service_id,
        "date": day.isoformat(),
    }
    return client.get("/availability", params=params | changes)


def local_times(client, business, day):
    return [slot["start_at_local"][11:16] for slot in get_slots(client, business, day).json()]


def test_slots_cover_the_working_day(client, salon):
    times = local_times(client, salon, date(2030, 7, 16))
    assert (times[0], times[1], times[-1]) == ("09:00", "09:15", "16:15")


def test_no_slots_on_a_day_off(client, salon):
    assert local_times(client, salon, date(2030, 7, 17)) == []


def test_booking_and_its_buffer_remove_slots(client, salon, book):
    assert book(salon, datetime(2030, 7, 16, 16, tzinfo=timezone.utc)).status_code == 201  # 9:00
    times = local_times(client, salon, date(2030, 7, 16))
    assert times[0] == "10:00"


def test_cancelled_booking_frees_its_slot(client, salon, book):
    booking = book(salon, datetime(2030, 7, 16, 16, tzinfo=timezone.utc)).json()
    client.patch(f"/bookings/{booking['id']}/cancel", headers=salon.auth)
    assert local_times(client, salon, date(2030, 7, 16))[0] == "09:00"


@pytest.mark.parametrize(
    "day, utc_start",
    [
        (date(2030, 3, 3), "17:00"),  # standard time
        (date(2030, 3, 10), "16:00"),  # daylight saving starts
        (date(2030, 11, 3), "17:00"),  # daylight saving ends
    ],
)
def test_daylight_saving(client, salon, day, utc_start):
    slot = get_slots(client, salon, day).json()[0]
    assert slot["start_at_utc"][11:16] == utc_start
    assert slot["start_at_local"].startswith(f"{day}T09:00")


@pytest.mark.parametrize(
    "changes",
    [
        {"day_of_week": 7},
        {"day_of_week": -1},
        {"start_time": "17:00", "end_time": "09:00"},
        {"start_time": "09:00Z"},
    ],
)
def test_invalid_rule_is_rejected(client, business, changes):
    assert add_rule(client, business, **changes).status_code == 422


def test_cannot_add_rules_to_another_business(client, business, make_business):
    other = make_business("other")
    assert add_rule(client, business, staff_id=other.staff_id).status_code == 404
    assert set_hours(client, business, [], staff_id=other.staff_id).status_code == 404
    assert len(local_times(client, other, date(2030, 7, 16))) > 0


def test_add_rule_once_per_day(client, salon):
    assert add_rule(client, salon, day_of_week=2).status_code == 201
    assert add_rule(client, salon, day_of_week=2).status_code == 409


def test_setting_hours_replaces_the_week(client, salon):
    assert set_hours(client, salon, [day_hours(2, "10:00", "12:00")]).status_code == 200
    assert local_times(client, salon, date(2030, 7, 16)) == []
    assert local_times(client, salon, date(2030, 7, 17))[0] == "10:00"


@pytest.mark.parametrize(
    "week",
    [[day_hours(7)], [day_hours(1, "17:00", "09:00")], [day_hours(1), day_hours(1, "18:00", "20:00")]],
)
def test_invalid_week_is_rejected_and_keeps_the_old_one(client, salon, week):
    assert set_hours(client, salon, week).status_code == 422
    assert local_times(client, salon, date(2030, 7, 16))[0] == "09:00"


def test_every_offered_slot_can_be_booked(client, salon, book):
    while slots := get_slots(client, salon, date(2030, 7, 16)).json():
        assert book(salon, datetime.fromisoformat(slots[0]["start_at_utc"])).status_code == 201


def test_missing_or_mixed_records_are_not_found(client, salon, make_business):
    other = make_business("other")
    day = date(2030, 7, 16)
    assert get_slots(client, salon, day, staff_id=999999).status_code == 404
    assert get_slots(client, salon, day, service_id=999999).status_code == 404
    assert get_slots(client, salon, day, service_id=other.service_id).status_code == 404
