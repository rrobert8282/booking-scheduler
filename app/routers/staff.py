from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Staff, Business
from app.schemas.staff import StaffCreate, StaffResponse

router = APIRouter(tags=["staff"])


@router.post("/staff", response_model=StaffResponse, status_code=201)
def create_staff(payload: StaffCreate, db: Session = Depends(get_db)):
    business = db.query(Business).filter(Business.id == payload.business_id).first()
    if business is None:
        raise HTTPException(status_code=404, detail="Business not found")

    staff = Staff(business_id=payload.business_id, name=payload.name)
    db.add(staff)
    db.commit()
    db.refresh(staff)
    return staff


@router.get("/staff/{staff_id}", response_model=StaffResponse)
def get_staff(staff_id: int, db: Session = Depends(get_db)):
    staff = db.query(Staff).filter(Staff.id == staff_id).first()
    if staff is None:
        raise HTTPException(status_code=404, detail="Staff not found")
    return staff


@router.get("/businesses/{business_id}/staff", response_model=list[StaffResponse])
def list_staff_for_business(business_id: int, db: Session = Depends(get_db)):
    return db.query(Staff).filter(Staff.business_id == business_id).all()
