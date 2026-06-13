"""Reusable API response models."""

from pydantic import BaseModel, Field


class MessageResponse(BaseModel):
    success: bool = True
    message: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class DispatchResponse(BaseModel):
    success: bool = True
    message: str
    ids: list[int] = Field(default_factory=list)
