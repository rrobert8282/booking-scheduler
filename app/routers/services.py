from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Service, Business
from app.schemas.service import ServiceCreate, ServiceResponse
from app.auth.dependencies import get_current_business

router = APIRouter(tags=["services"])


@router.post("/services", response_model=ServiceResponse, status_code=201)
def create_service(
    payload: ServiceCreate,
    db: Session = Depends(get_db),
    current_business: Business = Depends(get_current_business),
):
    service = Service(
        business_id=current_business.id,
        name=payload.name,
        duration_minutes=payload.duration_minutes,
        buffer_before_minutes=payload.buffer_before_minutes,
        buffer_after_minutes=payload.buffer_after_minutes,
    )
    db.add(service)
    db.commit()
    db.refresh(service)
    return service


@router.get("/services/{service_id}", response_model=ServiceResponse)
def get_service(service_id: int, db: Session = Depends(get_db)):
    service = db.query(Service).filter(Service.id == service_id).first()
    if service is None:
        raise HTTPException(status_code=404, detail="Service not found")
    return service


@router.get("/businesses/{business_id}/services", response_model=list[ServiceResponse])
def list_services_for_business(business_id: int, db: Session = Depends(get_db)):
    return db.query(Service).filter(Service.business_id == business_id).all()
