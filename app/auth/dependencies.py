from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Business
from app.auth.jwt_handler import decode_access_token

bearer_scheme = HTTPBearer()


def get_current_business(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Business:
    token = credentials.credentials
    business_id = decode_access_token(token)
    if business_id is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    business = db.query(Business).filter(Business.id == business_id).first()
    if business is None:
        raise HTTPException(status_code=401, detail="Business not found")

    return business
