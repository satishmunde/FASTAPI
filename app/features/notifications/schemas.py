from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from app.features.notifications.models import Notification


class FCMDeviceRegister(BaseModel):
    registration_id: str
    device_id: Optional[str] = None
    device_name: Optional[str] = None
    type: str = "android"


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

    model_config = {"from_attributes": True}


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

    model_config = {"from_attributes": True}

    @classmethod
    def from_notification(cls, notification: "Notification") -> "NotificationResponse":
        return cls(
            id=notification.id,
            title=notification.title,
            message=notification.message,
            notification_type=notification.notification_type,
            image_url=notification.image_url,
            metadata=notification.get_metadata(),
            is_read=notification.is_read,
            created_at=notification.created_at,
        )


class NotificationListResponse(BaseModel):
    """Paginated notification list (G-API-02)."""
    items: List[NotificationResponse]
    total: int
    limit: int
    offset: int
    total_unread: Optional[int] = None
