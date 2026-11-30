from datetime import date as Date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_business
from app.core.exceptions import NotFoundError, SlotConflictError
from app.database import get_db, get_or_404, save
from app.models import AvailabilityRule, Business, Service, Staff
from app.schemas.availability import (
    AvailabilityRuleCreate,
    AvailabilityRuleResponse,
    AvailabilitySlotResponse,
    WorkingWeek,
)
from app.services.availability_service import get_open_slots

router = APIRouter(tags=["availability"])


def check_own_staff(db: Session, business: Business, staff_id: int) -> None:
    # Locked so concurrent changes to the same hours run one at a time.
    staff = db.get(Staff, staff_id, with_for_update=True)
    if staff is None or staff.business_id != business.id:
        raise NotFoundError("Staff not found")


@router.post("/availability-rules", response_model=AvailabilityRuleResponse, status_code=201)
def create_availability_rule(
    payload: AvailabilityRuleCreate,
    db: Session = Depends(get_db),
    current_business: Business = Depends(get_current_business),
):
    check_own_staff(db, current_business, payload.staff_id)
    existing = db.query(AvailabilityRule).filter_by(
        staff_id=payload.staff_id, day_of_week=payload.day_of_week
    )
    if existing.first():
        raise SlotConflictError("This day already has working hours")
    return save(db, AvailabilityRule(**payload.model_dump()))


@router.put("/staff/{staff_id}/working-hours", response_model=list[AvailabilityRuleResponse])
def set_working_hours(
    staff_id: int,
    week: WorkingWeek,
    db: Session = Depends(get_db),
    current_business: Business = Depends(get_current_business),
):
    """Replace the whole week. Days left out are days off."""
    check_own_staff(db, current_business, staff_id)
    rules = [AvailabilityRule(staff_id=staff_id, **day.model_dump()) for day in week]
    db.query(AvailabilityRule).filter_by(staff_id=staff_id).delete()
    db.add_all(rules)
    db.commit()
    return rules


@router.get("/availability", response_model=list[AvailabilitySlotResponse])
def get_availability(
    staff_id: int, service_id: int, date: Date, db: Session = Depends(get_db)
):
    staff = get_or_404(db, Staff, staff_id)
    service = get_or_404(db, Service, service_id)
    if service.business_id != staff.business_id:
        raise NotFoundError("Service not found")
    business = db.get(Business, staff.business_id)
    return get_open_slots(db, business, staff_id, service, date)
