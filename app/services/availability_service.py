from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from app.models import AvailabilityRule, Booking, Business, Service
from app.schemas.business import BusinessSettings
from app.services.timezone_utils import combine_local_to_utc, utc_to_local

MAX_BUFFER = timedelta(days=1)


def get_open_slots(
    db: Session, business: Business, staff_id: int, service: Service, target_date: date
) -> list[dict]:
    """Open slots on a calendar date in the business's timezone."""
    tz = business.timezone
    hours = get_working_hours(db, staff_id, target_date, tz)
    if hours is None:
        return []

    start, closing = hours
    nearby = get_nearby_bookings(db, staff_id, start, closing)
    duration = timedelta(minutes=service.duration_minutes)
    settings = BusinessSettings.model_validate(business.settings)
    increment = timedelta(minutes=settings.slot_increment_minutes)

    slots = []
    while start + duration <= closing:
        end = start + duration
        if is_free(start, end, service, nearby):
            slots.append(
                {
                    "start_at_utc": start.isoformat(),
                    "end_at_utc": end.isoformat(),
                    "start_at_local": utc_to_local(start, tz).isoformat(),
                    "end_at_local": utc_to_local(end, tz).isoformat(),
                }
            )
        start += increment
    return slots


def get_working_hours(
    db: Session, staff_id: int, target_date: date, tz: str
) -> tuple[datetime, datetime] | None:
    rule = (
        db.query(AvailabilityRule)
        .filter(
            AvailabilityRule.staff_id == staff_id,
            AvailabilityRule.day_of_week == target_date.weekday(),
        )
        .order_by(AvailabilityRule.id)
        .first()
    )
    if rule is None:
        return None
    return (
        combine_local_to_utc(target_date, rule.start_time, tz),
        combine_local_to_utc(target_date, rule.end_time, tz),
    )


def get_nearby_bookings(db: Session, staff_id: int, start: datetime, end: datetime) -> list:
    """Active bookings close enough for their buffers to reach the period."""
    return (
        db.query(Booking, Service)
        .join(Service, Service.id == Booking.service_id)
        .filter(
            Booking.staff_id == staff_id,
            Booking.status != "cancelled",
            Booking.start_at < end + MAX_BUFFER,
            Booking.end_at > start - MAX_BUFFER,
        )
        .all()
    )


def is_free(start: datetime, end: datetime, service: Service, nearby: list) -> bool:
    """Between two bookings, the longer of their two buffers applies."""
    for booking, other in nearby:
        gap_before = max(other.buffer_after_minutes, service.buffer_before_minutes)
        gap_after = max(service.buffer_after_minutes, other.buffer_before_minutes)
        if (
            start < booking.end_at + timedelta(minutes=gap_before)
            and end > booking.start_at - timedelta(minutes=gap_after)
        ):
            return False
    return True
