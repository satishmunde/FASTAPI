from datetime import datetime
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field


class FCMDeviceRegister(BaseModel):
    registration_id: str = Field(..., description="FCM Token")
    device_id: Optional[str] = None
    device_name: Optional[str] = None
    type: str = Field("android", description="android, ios, web")


class FCMDeviceResponse(BaseModel):
    id: int
    registration_id: str
    device_id: Optional[str]
    device_name: Optional[str]
    type: str
    active: bool
    last_used: datetime
    created_at: datetime
    was_deactivated: int = 0
    created: bool = True

    class Config:
        from_attributes = True


class NotificationCreate(BaseModel):
    title: str
    message: str
    notification_type: str = "generic"
    image_url: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    user_id: Optional[int] = None
    phone_number: Optional[str] = None


class NotificationResponse(BaseModel):
    id: int
    title: str
    message: str
    notification_type: str
    image_url: Optional[str]
    metadata: Dict[str, Any]
    is_read: bool
    created_at: datetime

    class Config:
        from_attributes = True
