from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth.jwt_handler import decode_access_token
from app.database import get_db
from app.models import Business

bearer_scheme = HTTPBearer()


def get_current_business(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Business:
    business_id = decode_access_token(credentials.credentials)
    business = db.get(Business, business_id) if business_id else None
    if business is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return business
