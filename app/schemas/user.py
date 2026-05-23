from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TokenPayload(BaseModel):
    sub: Optional[str] = None
    type: Optional[str] = None
    exp: Optional[int] = None


class ProfileBase(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[EmailStr] = None
    avatar_url: Optional[str] = None


class ProfileUpdate(ProfileBase):
    pass


class ProfileResponse(ProfileBase):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class UserBase(BaseModel):
    phone_number: str = Field(..., description="Phone number with country code")


class UserCreate(UserBase):
    password: Optional[str] = Field(None, min_length=6)


class OTPRequest(UserBase):
    pass


class OTPVerify(UserBase):
    otp: str = Field(..., min_length=4, max_length=6)
    password: Optional[str] = Field(None, min_length=6, description="Optional password to set if registering")


class UserLogin(BaseModel):
    phone_number: str = Field(...)
    password: str = Field(...)


class UserResponse(UserBase):
    id: int
    is_active: bool
    is_verified: bool
    created_at: datetime
    profile: Optional[ProfileResponse] = None

    class Config:
        from_attributes = True
