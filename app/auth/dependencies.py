from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth.jwt_handler import decode_access_token
from app.database import get_db
from app.models import Business

bearer_scheme = HTTPBearer()
optional_bearer_scheme = HTTPBearer(auto_error=False)


def get_signed_in_business_id(
    credentials: HTTPAuthorizationCredentials | None = Depends(optional_bearer_scheme),
) -> int | None:
    """The business a valid token belongs to, for public endpoints that also serve visitors."""
    return decode_access_token(credentials.credentials) if credentials else None


def get_current_business(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Business:
    business_id = decode_access_token(credentials.credentials)
    business = db.get(Business, business_id) if business_id else None
    if business is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return business
