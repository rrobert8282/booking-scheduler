from datetime import date, time

from app.models import Business, Staff, Service, AvailabilityRule, Booking
from app.services.availability_service import get_open_slots
from app.services.timezone_utils import combine_local_to_utc


def _make_business_with_staff(db, tz_name="America/Tijuana"):
    biz = Business(name="Test Salon", timezone=tz_name)
    db.add(biz)
    db.flush()

    staff = Staff(business_id=biz.id, name="Maria")
    db.add(staff)
    db.flush()

    service = Service(
        business_id=biz.id, name="Haircut", duration_minutes=45,
        buffer_before_minutes=0, buffer_after_minutes=15,
    )
    db.add(service)
    db.flush()

    return biz, staff, service


def test_basic_availability_no_bookings(db_session):
    db = db_session
    biz, staff, service = _make_business_with_staff(db)

    # Tuesday 9am-5pm rule (day_of_week: 0=Monday, so Tuesday=1)
    rule = AvailabilityRule(staff_id=staff.id, day_of_week=1, start_time=time(9, 0), end_time=time(17, 0))
    db.add(rule)
    db.commit()

    target_date = date(2026, 7, 14)  # a Tuesday
    slots = get_open_slots(db, biz, staff.id, service, target_date)

    assert len(slots) > 0
    assert slots[0]["start_at_local"].startswith("2026-07-14T09:00")


def test_booking_removes_slot(db_session):
    db = db_session
    biz, staff, service = _make_business_with_staff(db)

    rule = AvailabilityRule(staff_id=staff.id, day_of_week=1, start_time=time(9, 0), end_time=time(17, 0))
    db.add(rule)
    db.commit()

    target_date = date(2026, 7, 14)

    # Book the 9:00 slot
    start_utc = combine_local_to_utc(target_date, time(9, 0), biz.timezone)
    end_utc = combine_local_to_utc(target_date, time(9, 45), biz.timezone)
    booking = Booking(
        business_id=biz.id, staff_id=staff.id, service_id=service.id,
        client_name="Client A", client_email="a@example.com",
        start_at=start_utc, end_at=end_utc,
    )
    db.add(booking)
    db.commit()

    slots = get_open_slots(db, biz, staff.id, service, target_date)

    # 9:00 slot should be gone; buffer_after=15min also blocks 9:45
    slot_starts = [s["start_at_local"] for s in slots]
    assert not any(s.startswith("2026-07-14T09:00") for s in slot_starts)
    assert not any(s.startswith("2026-07-14T09:45") for s in slot_starts)
    # 10:00 should be free (9:45 end + 15min buffer = 10:00)
    assert any(s.startswith("2026-07-14T10:00") for s in slot_starts)


def test_dst_boundary_date(db_session):
    """
    Sanity check: generating slots on a date near a DST transition
    shouldn't crash or produce nonsensical local times.
    US DST 2026 spring-forward is March 8th.
    """
    db = db_session
    biz, staff, service = _make_business_with_staff(db, tz_name="America/Tijuana")

    rule = AvailabilityRule(staff_id=staff.id, day_of_week=6, start_time=time(9, 0), end_time=time(17, 0))
    db.add(rule)
    db.commit()

    target_date = date(2026, 3, 8)  # a Sunday, DST changeover day
    slots = get_open_slots(db, biz, staff.id, service, target_date)

    assert len(slots) > 0
    for s in slots:
        assert s["start_at_local"].startswith("2026-03-08")
