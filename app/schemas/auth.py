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


LowercaseEmail = Annotated[EmailStr, AfterValidator(str.lower)]


class SignupRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    timezone: Annotated[str, AfterValidator(check_timezone)]
    email: LowercaseEmail
    password: Annotated[str, Field(min_length=15), AfterValidator(check_password)]


class LoginRequest(BaseModel):
    email: LowercaseEmail
    password: str = Field(max_length=200)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
