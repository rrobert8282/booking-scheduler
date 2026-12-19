from datetime import datetime, timedelta, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import BookingError, NotFoundError, SlotConflictError
from app.database import get_or_404, save
from app.models import Booking, Business, Service, Staff
from app.schemas.booking import BookingCreate
from app.schemas.business import BusinessSettings
from app.services.availability_service import get_nearby_bookings, get_working_hours, is_free
from app.services.timezone_utils import utc_to_local


def create_booking(db: Session, payload: BookingCreate) -> Booking:
    business = get_or_404(db, Business, payload.business_id)
    service = get_or_404(db, Service, payload.service_id)
    staff = get_or_404(db, Staff, payload.staff_id)
    if service.business_id != business.id:
        raise NotFoundError("Service not found")
    if staff.business_id != business.id:
        raise NotFoundError("Staff not found")

    booking = Booking(**payload.model_dump(exclude={"start_at_utc"}))
    return save_booking(db, business, service, payload.start_at_utc, booking)


def get_booking(db: Session, business: Business, booking_id: int, lock: bool = False) -> Booking:
    booking = db.get(Booking, booking_id, with_for_update=lock or None)
    if booking is None or booking.business_id != business.id:
        raise NotFoundError("Booking not found")
    return booking


def cancel_booking(db: Session, business: Business, booking_id: int) -> Booking:
    booking = get_booking(db, business, booking_id, lock=True)
    mark_cancelled(business, booking)
    return save(db, booking)


def reschedule_booking(
    db: Session, business: Business, booking_id: int, new_start: datetime
) -> Booking:
    """Cancel the booking and create a new one linked to it."""
    old = get_booking(db, business, booking_id, lock=True)
    mark_cancelled(business, old)
    db.flush()  # frees the old time for the new booking

    new = Booking(
        business_id=old.business_id,
        staff_id=old.staff_id,
        service_id=old.service_id,
        client_name=old.client_name,
        client_email=old.client_email,
        client_phone=old.client_phone,
        custom_fields=old.custom_fields,
        rescheduled_from_id=old.id,
    )
    return save_booking(db, business, db.get(Service, old.service_id), new_start, new)


def mark_cancelled(business: Business, booking: Booking) -> None:
    if booking.status == "cancelled":
        raise BookingError("Booking is already cancelled")

    now = datetime.now(timezone.utc)
    notice_hours = BusinessSettings.model_validate(business.settings).cancellation_window_hours
    if notice_hours > 0 and now > booking.start_at - timedelta(hours=notice_hours):
        raise BookingError(f"Changes require at least {notice_hours} hours' notice.")

    booking.status = "cancelled"
    booking.cancelled_at = now


def save_booking(
    db: Session, business: Business, service: Service, start: datetime, booking: Booking
) -> Booking:
    if start <= datetime.now(timezone.utc):
        raise BookingError("Cannot book a time in the past")

    booking.start_at = start
    booking.end_at = start + timedelta(minutes=service.duration_minutes)
    booking.status = "confirmed"
    check_slot(db, business, service, booking)
    try:
        return save(db, booking)
    except IntegrityError as error:
        db.rollback()
        if "no_overlapping_bookings" in str(error.orig):
            raise SlotConflictError("This time slot is no longer available.") from error
        raise


def check_slot(db: Session, business: Business, service: Service, booking: Booking) -> None:
    # Locking the staff member makes concurrent bookings check buffers one at a time.
    db.get(Staff, booking.staff_id, with_for_update=True)

    local_date = utc_to_local(booking.start_at, business.timezone).date()
    hours = get_working_hours(db, booking.staff_id, local_date, business.timezone)
    if hours is None or booking.start_at < hours[0] or booking.end_at > hours[1]:
        raise BookingError("This time is outside working hours")

    nearby = get_nearby_bookings(db, booking.staff_id, booking.start_at, booking.end_at)
    if not is_free(booking.start_at, booking.end_at, service, nearby):
        raise SlotConflictError("This time slot is no longer available.")
