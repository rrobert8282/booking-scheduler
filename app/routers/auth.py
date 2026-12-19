from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.jwt_handler import create_access_token
from app.auth.security import UNKNOWN_ACCOUNT_HASH, hash_password, verify_password
from app.database import get_db, save
from app.models import Business
from app.rate_limit import check_failed_logins, limit_logins, limit_signups, record_failed_login
from app.schemas.auth import LoginRequest, SignupRequest, TokenResponse

router = APIRouter(prefix="/auth", tags=["auth"])


def find_by_email(db: Session, email: str) -> Business | None:
    return db.query(Business).filter(Business.email == email).first()


@router.post(
    "/signup", response_model=TokenResponse, status_code=201, dependencies=[Depends(limit_signups)]
)
def signup(payload: SignupRequest, db: Session = Depends(get_db)):
    if find_by_email(db, payload.email):
        raise HTTPException(status_code=400, detail="Email already registered")

    business = save(
        db,
        Business(
            **payload.model_dump(exclude={"password"}),
            password_hash=hash_password(payload.password),
        ),
    )
    return TokenResponse(access_token=create_access_token(business.id))


@router.post("/login", response_model=TokenResponse, dependencies=[Depends(limit_logins)])
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    check_failed_logins(payload.email)
    business = find_by_email(db, payload.email)
    known_hash = business.password_hash if business else None
    password_matches = verify_password(payload.password, known_hash or UNKNOWN_ACCOUNT_HASH)
    if known_hash is None or not password_matches:
        record_failed_login(payload.email)
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return TokenResponse(access_token=create_access_token(business.id))
