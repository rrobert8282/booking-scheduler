from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db, get_or_404
from app.models import Business
from app.schemas.business import BusinessResponse

router = APIRouter(prefix="/businesses", tags=["businesses"])


@router.get("/{business_id}", response_model=BusinessResponse)
def get_business(business_id: int, db: Session = Depends(get_db)):
    return get_or_404(db, Business, business_id)
