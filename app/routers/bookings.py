from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_business, get_signed_in_business_id
from app.database import get_db
from app.models import Booking, Business, Service, Staff
from app.rate_limit import limit_bookings, limit_business_bookings
from app.schemas.booking import (
    BookingCreate,
    BookingListItem,
    BookingRescheduleRequest,
    BookingResponse,
    UtcDatetime,
)
from app.services import booking_service

router = APIRouter(prefix="/bookings", tags=["bookings"])


@router.post("", response_model=BookingResponse, status_code=201)
def create_booking(
    payload: BookingCreate,
    request: Request,
    db: Session = Depends(get_db),
    signed_in_business_id: int | None = Depends(get_signed_in_business_id),
):
    # A business adding its own bookings may do it all from one address, such as a front desk's.
    if signed_in_business_id != payload.business_id:
        limit_bookings(request)
    limit_business_bookings(payload.business_id)
    return booking_service.create_booking(db, payload)


@router.get("", response_model=list[BookingListItem])
def list_bookings(
    start_from: UtcDatetime | None = None,
    start_before: UtcDatetime | None = None,
    status: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_business: Business = Depends(get_current_business),
):
    """The authenticated business's bookings, earliest first."""
    query = (
        db.query(Booking, Service.name, Staff.name)
        .join(Service, Service.id == Booking.service_id)
        .join(Staff, Staff.id == Booking.staff_id)
        .filter(Booking.business_id == current_business.id)
    )
    if start_from:
        query = query.filter(Booking.start_at >= start_from)
    if start_before:
        query = query.filter(Booking.start_at < start_before)
    if status:
        query = query.filter(Booking.status == status)

    rows = query.order_by(Booking.start_at, Booking.id).limit(limit).all()
    return [
        BookingListItem(
            **BookingResponse.model_validate(booking).model_dump(),
            service_name=service_name,
            staff_name=staff_name,
        )
        for booking, service_name, staff_name in rows
    ]


@router.get("/{booking_id}", response_model=BookingResponse)
def get_booking(
    booking_id: int,
    db: Session = Depends(get_db),
    current_business: Business = Depends(get_current_business),
):
    return booking_service.get_booking(db, current_business, booking_id)


@router.patch("/{booking_id}/cancel", response_model=BookingResponse)
def cancel_booking(
    booking_id: int,
    db: Session = Depends(get_db),
    current_business: Business = Depends(get_current_business),
):
    return booking_service.cancel_booking(db, current_business, booking_id)


@router.patch("/{booking_id}/reschedule", response_model=BookingResponse)
def reschedule_booking(
    booking_id: int,
    payload: BookingRescheduleRequest,
    db: Session = Depends(get_db),
    current_business: Business = Depends(get_current_business),
):
    return booking_service.reschedule_booking(
        db, current_business, booking_id, payload.new_start_at_utc
    )
