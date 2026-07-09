from datetime import date, datetime, timedelta
from sqlalchemy.orm import Session

from app.models import AvailabilityRule, Booking, Service, Business
from app.services.timezone_utils import (
    local_day_bounds_to_utc,
    combine_local_to_utc,
    utc_to_local,
)

DEFAULT_SLOT_INCREMENT_MINUTES = 15


def get_open_slots(
    db: Session,
    business: Business,
    staff_id: int,
    service: Service,
    target_date: date,
) -> list[dict]:
    """
    Compute open booking slots for a given staff member, service, and
    calendar date (interpreted in the business's local timezone).

    Candidate start times are generated on a fixed grid (e.g. every 15
    minutes), independent of the service's duration. This means the same
    grid of possible start times applies regardless of which service is
    being booked, and gaps between existing bookings are used efficiently
    even when they don't neatly divide by the service's exact duration.
    """
    tz_name = business.timezone
    increment_minutes = business.settings.get(
        "slot_increment_minutes", DEFAULT_SLOT_INCREMENT_MINUTES
    )
    increment = timedelta(minutes=increment_minutes)

    # Step 1 — anchor the requested date in the business's timezone
    day_start_utc, day_end_utc = local_day_bounds_to_utc(target_date, tz_name)

    # Step 2 — find the recurring rule for this day of week
    # Python's date.weekday(): 0=Monday .. 6=Sunday (matches our schema)
    day_of_week = target_date.weekday()
    rule = (
        db.query(AvailabilityRule)
        .filter(
            AvailabilityRule.staff_id == staff_id,
            AvailabilityRule.day_of_week == day_of_week,
        )
        .first()
    )
    if rule is None:
        return []  # staff doesn't work this day

    # Step 3 — generate candidate slots on a fixed increment grid, in
    # local time, then convert each to UTC. Each candidate must have
    # enough room for the full service duration before the rule's end time.
    duration = timedelta(minutes=service.duration_minutes)
    candidates = []

    current_start_utc = combine_local_to_utc(target_date, rule.start_time, tz_name)
    rule_end_utc = combine_local_to_utc(target_date, rule.end_time, tz_name)

    while current_start_utc + duration <= rule_end_utc:
        candidates.append((current_start_utc, current_start_utc + duration))
        current_start_utc += increment

    # Step 4 — pull existing bookings for this staff member overlapping the day
    existing_bookings = (
        db.query(Booking)
        .filter(
            Booking.staff_id == staff_id,
            Booking.status != "cancelled",
            Booking.start_at < day_end_utc,
            Booking.end_at > day_start_utc,
        )
        .all()
    )

    # Step 5 — expand each booking by its service's buffer, then filter
    # out any candidate slot that overlaps an occupied window
    occupied_windows = []
    for booking in existing_bookings:
        booking_service = db.query(Service).filter(Service.id == booking.service_id).first()
        buffer_before = timedelta(minutes=booking_service.buffer_before_minutes if booking_service else 0)
        buffer_after = timedelta(minutes=booking_service.buffer_after_minutes if booking_service else 0)
        occupied_windows.append(
            (booking.start_at - buffer_before, booking.end_at + buffer_after)
        )

    def overlaps(a_start, a_end, b_start, b_end) -> bool:
        return a_start < b_end and a_end > b_start

    open_slots = [
        (start, end)
        for start, end in candidates
        if not any(overlaps(start, end, occ_start, occ_end) for occ_start, occ_end in occupied_windows)
    ]

    # Step 6 — return both UTC and business-local representations
    return [
        {
            "start_at_utc": start.isoformat(),
            "end_at_utc": end.isoformat(),
            "start_at_local": utc_to_local(start, tz_name).isoformat(),
            "end_at_local": utc_to_local(end, tz_name).isoformat(),
        }
        for start, end in open_slots
    ]
