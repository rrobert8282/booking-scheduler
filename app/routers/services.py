from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_business
from app.core.exceptions import NotFoundError
from app.database import get_db, get_or_404, save
from app.models import Business, Service
from app.schemas.service import BufferUpdate, ServiceCreate, ServiceResponse

router = APIRouter(tags=["services"])


@router.post("/services", response_model=ServiceResponse, status_code=201)
def create_service(
    payload: ServiceCreate,
    db: Session = Depends(get_db),
    current_business: Business = Depends(get_current_business),
):
    return save(db, Service(business_id=current_business.id, **payload.model_dump()))


@router.put("/services/{service_id}/buffers", response_model=ServiceResponse)
def set_buffers(
    service_id: int,
    payload: BufferUpdate,
    db: Session = Depends(get_db),
    current_business: Business = Depends(get_current_business),
):
    service = get_or_404(db, Service, service_id)
    if service.business_id != current_business.id:
        raise NotFoundError("Service not found")
    service.buffer_before_minutes = payload.buffer_before_minutes
    service.buffer_after_minutes = payload.buffer_after_minutes
    return save(db, service)


@router.get("/services/{service_id}", response_model=ServiceResponse)
def get_service(service_id: int, db: Session = Depends(get_db)):
    return get_or_404(db, Service, service_id)


@router.get("/businesses/{business_id}/services", response_model=list[ServiceResponse])
def list_services_for_business(business_id: int, db: Session = Depends(get_db)):
    return db.query(Service).filter(Service.business_id == business_id).all()
