from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_business
from app.database import get_db, get_or_404, save
from app.models import Business, Staff
from app.schemas.staff import StaffCreate, StaffResponse

router = APIRouter(tags=["staff"])


@router.post("/staff", response_model=StaffResponse, status_code=201)
def create_staff(
    payload: StaffCreate,
    db: Session = Depends(get_db),
    current_business: Business = Depends(get_current_business),
):
    return save(db, Staff(business_id=current_business.id, **payload.model_dump()))


@router.get("/staff/{staff_id}", response_model=StaffResponse)
def get_staff(staff_id: int, db: Session = Depends(get_db)):
    return get_or_404(db, Staff, staff_id)


@router.get("/businesses/{business_id}/staff", response_model=list[StaffResponse])
def list_staff_for_business(business_id: int, db: Session = Depends(get_db)):
    return db.query(Staff).filter(Staff.business_id == business_id).all()
