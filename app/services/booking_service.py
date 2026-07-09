from datetime import datetime, timedelta, timezone
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Booking, Service, Staff, Business
from app.core.exceptions import (
    SlotConflictError,
    BookingNotFoundError,
    InvalidBookingStateError,
)

DEFAULT_CANCELLATION_WINDOW_HOURS = 0  # 0 = no restriction unless business configures one


def create_booking(
    db: Session,
    business_id: int,
    staff_id: int,
    service_id: int,
    client_name: str,
    client_email: str,
    client_phone: str | None,
    start_at_utc: datetime,
    custom_fields: dict,
) -> Booking:
    service = db.query(Service).filter(Service.id == service_id).first()
    if service is None:
        raise ValueError("Service not found")

    if start_at_utc <= datetime.now(timezone.utc):
        raise ValueError("Cannot book a time in the past")

    end_at_utc = start_at_utc + timedelta(minutes=service.duration_minutes)

    booking = Booking(
        business_id=business_id,
        staff_id=staff_id,
        service_id=service_id,
        client_name=client_name,
        client_email=client_email,
        client_phone=client_phone,
        start_at=start_at_utc,
        end_at=end_at_utc,
        status="confirmed",
        custom_fields=custom_fields,
    )
    db.add(booking)

    try:
        db.commit()
    except IntegrityError as e:
        db.rollback()
        if "no_overlapping_bookings" in str(e.orig):
            raise SlotConflictError(
                "This time slot is no longer available for the selected staff member."
            ) from e
        raise

    db.refresh(booking)
    return booking


def cancel_booking(db: Session, booking_id: int) -> Booking:
    booking = db.query(Booking).filter(Booking.id == booking_id).first()
    if booking is None:
        raise BookingNotFoundError(f"Booking {booking_id} not found")

    if booking.status == "cancelled":
        raise InvalidBookingStateError("Booking is already cancelled")

    business = db.query(Business).filter(Business.id == booking.business_id).first()
    window_hours = business.settings.get(
        "cancellation_window_hours", DEFAULT_CANCELLATION_WINDOW_HOURS
    )

    if window_hours > 0:
        cutoff = booking.start_at - timedelta(hours=window_hours)
        if datetime.now(timezone.utc) > cutoff:
            raise InvalidBookingStateError(
                f"Cancellations require at least {window_hours} hours' notice."
            )

    booking.status = "cancelled"
    booking.cancelled_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(booking)
    return booking


def reschedule_booking(
    db: Session,
    booking_id: int,
    new_start_at_utc: datetime,
) -> Booking:
    old_booking = db.query(Booking).filter(Booking.id == booking_id).first()
    if old_booking is None:
        raise BookingNotFoundError(f"Booking {booking_id} not found")

    if old_booking.status == "cancelled":
        raise InvalidBookingStateError("Cannot reschedule a cancelled booking")

    if new_start_at_utc <= datetime.now(timezone.utc):
        raise ValueError("Cannot reschedule to a time in the past")

    service = db.query(Service).filter(Service.id == old_booking.service_id).first()
    new_end_at_utc = new_start_at_utc + timedelta(minutes=service.duration_minutes)

    new_booking = Booking(
        business_id=old_booking.business_id,
        staff_id=old_booking.staff_id,
        service_id=old_booking.service_id,
        client_name=old_booking.client_name,
        client_email=old_booking.client_email,
        client_phone=old_booking.client_phone,
        start_at=new_start_at_utc,
        end_at=new_end_at_utc,
        status="confirmed",
        custom_fields=old_booking.custom_fields,
        rescheduled_from_id=old_booking.id,
    )
    db.add(new_booking)

    old_booking.status = "cancelled"
    old_booking.cancelled_at = datetime.now(timezone.utc)

    try:
        db.commit()
    except IntegrityError as e:
        db.rollback()
        if "no_overlapping_bookings" in str(e.orig):
            raise SlotConflictError(
                "The requested new time is no longer available."
            ) from e
        raise

    db.refresh(new_booking)
    return new_booking
