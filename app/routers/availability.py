from datetime import date as date_type

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Staff, Service, Business, AvailabilityRule
from app.schemas.availability import (
    AvailabilitySlotResponse,
    AvailabilityRuleCreate,
    AvailabilityRuleResponse,
)
from app.services.availability_service import get_open_slots
from app.auth.dependencies import get_current_business

router = APIRouter(tags=["availability"])


@router.post("/availability-rules", response_model=AvailabilityRuleResponse, status_code=201)
def create_availability_rule(
    payload: AvailabilityRuleCreate,
    db: Session = Depends(get_db),
    current_business: Business = Depends(get_current_business),
):
    staff = db.query(Staff).filter(Staff.id == payload.staff_id).first()
    if staff is None:
        raise HTTPException(status_code=404, detail="Staff not found")
    if staff.business_id != current_business.id:
        raise HTTPException(status_code=403, detail="This staff member does not belong to your business")

    rule = AvailabilityRule(
        staff_id=payload.staff_id,
        day_of_week=payload.day_of_week,
        start_time=payload.start_time,
        end_time=payload.end_time,
    )
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


@router.get("/availability", response_model=list[AvailabilitySlotResponse])
def get_availability(
    staff_id: int = Query(...),
    service_id: int = Query(...),
    date: date_type = Query(...),
    db: Session = Depends(get_db),
):
    staff = db.query(Staff).filter(Staff.id == staff_id).first()
    if staff is None:
        raise HTTPException(status_code=404, detail="Staff not found")

    service = db.query(Service).filter(Service.id == service_id).first()
    if service is None:
        raise HTTPException(status_code=404, detail="Service not found")

    business = db.query(Business).filter(Business.id == staff.business_id).first()

    slots = get_open_slots(db, business, staff_id, service, date)
    return slots
