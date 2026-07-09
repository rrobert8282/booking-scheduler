from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Business
from app.schemas.auth import SignupRequest, LoginRequest, TokenResponse
from app.auth.security import hash_password, verify_password
from app.auth.jwt_handler import create_access_token

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", response_model=TokenResponse, status_code=201)
def signup(payload: SignupRequest, db: Session = Depends(get_db)):
    existing = db.query(Business).filter(Business.email == payload.email).first()
    if existing is not None:
        raise HTTPException(status_code=400, detail="Email already registered")

    business = Business(
        name=payload.name,
        timezone=payload.timezone,
        email=payload.email,
        password_hash=hash_password(payload.password),
    )
    db.add(business)
    db.commit()
    db.refresh(business)

    token = create_access_token(business.id)
    return TokenResponse(access_token=token)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    business = db.query(Business).filter(Business.email == payload.email).first()
    if business is None or business.password_hash is None:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if not verify_password(payload.password, business.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = create_access_token(business.id)
    return TokenResponse(access_token=token)
