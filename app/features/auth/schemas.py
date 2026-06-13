from typing import Optional

from pydantic import BaseModel, Field


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class OTPRequest(BaseModel):
    phone_number: str = Field(..., description="Phone number with country code")


class OTPVerify(BaseModel):
    phone_number: str
    otp: str = Field(..., min_length=4, max_length=6)
    password: Optional[str] = Field(None, min_length=6)


class UserLogin(BaseModel):
    phone_number: str
    password: str


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: str
    access_token: Optional[str] = None
