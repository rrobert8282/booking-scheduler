from datetime import datetime, timedelta, timezone
from jose import jwt, JWTError

from app.config import settings


def create_access_token(business_id: int) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.access_token_expire_minutes
    )
    payload = {"sub": str(business_id), "exp": expire}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> int | None:
    """Returns the business_id encoded in the token, or None if invalid/expired."""
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        business_id = payload.get("sub")
        return int(business_id) if business_id is not None else None
    except JWTError:
        return None
