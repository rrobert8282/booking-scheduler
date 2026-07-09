from pydantic import BaseModel, EmailStr


class SignupRequest(BaseModel):
    name: str
    timezone: str
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
