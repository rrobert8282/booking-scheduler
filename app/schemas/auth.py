from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AfterValidator, BaseModel, EmailStr, Field


def check_timezone(name: str) -> str:
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, OSError):
        raise ValueError("Unknown timezone")
    return name


def check_password(password: str) -> str:
    if len(password.encode()) > 72:
        raise ValueError("Password must be at most 72 bytes")  # bcrypt limit
    return password


class SignupRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    timezone: Annotated[str, AfterValidator(check_timezone)]
    email: EmailStr
    password: Annotated[str, Field(min_length=8), AfterValidator(check_password)]


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
