"""Reusable API response models."""

from typing import Any, Generic, TypeVar
from pydantic import BaseModel, Field, ConfigDict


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


DataT = TypeVar("DataT")

class BaseSchema(BaseModel):
    """Base Pydantic schema with standard ORM config."""
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

class APIResponse(BaseModel, Generic[DataT]):
    """Standardized API response wrapper."""
    success: bool = True
    message: str = "Operation successful"
    data: DataT | None = None
    meta: dict[str, Any] | None = None
