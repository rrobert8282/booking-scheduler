from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_business
from app.database import get_db
from app.models import Booking, Business, Service, Staff
from app.schemas.booking import (
    BookingCreate,
    BookingListItem,
    BookingResponse,
    BookingRescheduleRequest,
)
from app.services.booking_service import create_booking, cancel_booking, reschedule_booking
from app.core.exceptions import SlotConflictError, BookingNotFoundError, InvalidBookingStateError

router = APIRouter(prefix="/bookings", tags=["bookings"])


@router.post("", response_model=BookingResponse, status_code=201)
def create_booking_route(payload: BookingCreate, db: Session = Depends(get_db)):
    try:
        booking = create_booking(
            db=db,
            business_id=payload.business_id,
            staff_id=payload.staff_id,
            service_id=payload.service_id,
            client_name=payload.client_name,
            client_email=payload.client_email,
            client_phone=payload.client_phone,
            start_at_utc=payload.start_at_utc,
            custom_fields=payload.custom_fields,
        )
    except SlotConflictError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except ValueError as e:
        detail = str(e)
        status_code = 404 if "not found" in detail.lower() else 400
        raise HTTPException(status_code=status_code, detail=detail)
    return booking


def _as_utc(moment: datetime | None) -> datetime | None:
    # A time without a zone is taken as UTC, like every other time in this API.
    if moment is not None and moment.tzinfo is None:
        return moment.replace(tzinfo=timezone.utc)
    return moment


@router.get("", response_model=list[BookingListItem])
def list_bookings_route(
    start_from: datetime | None = Query(None, description="Only bookings starting at or after this UTC time"),
    start_before: datetime | None = Query(None, description="Only bookings starting before this UTC time"),
    status: str | None = Query(None, description="Only bookings with this status, e.g. confirmed or cancelled"),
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
    if start_from is not None:
        query = query.filter(Booking.start_at >= _as_utc(start_from))
    if start_before is not None:
        query = query.filter(Booking.start_at < _as_utc(start_before))
    if status is not None:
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
def get_booking(booking_id: int, db: Session = Depends(get_db)):
    booking = db.query(Booking).filter(Booking.id == booking_id).first()
    if booking is None:
        raise HTTPException(status_code=404, detail="Booking not found")
    return booking


@router.patch("/{booking_id}/cancel", response_model=BookingResponse)
def cancel_booking_route(booking_id: int, db: Session = Depends(get_db)):
    try:
        return cancel_booking(db, booking_id)
    except BookingNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except InvalidBookingStateError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.patch("/{booking_id}/reschedule", response_model=BookingResponse)
def reschedule_booking_route(
    booking_id: int, payload: BookingRescheduleRequest, db: Session = Depends(get_db)
):
    try:
        return reschedule_booking(db, booking_id, payload.new_start_at_utc)
    except SlotConflictError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except BookingNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except InvalidBookingStateError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
