import json
from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from app.core.database import Base


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    notification_type = Column(String(100), default="generic")
    image_url = Column(String(255), nullable=True)
    metadata_json = Column(Text, default="{}")  # Saved as raw JSON string
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    # Relationships
    user = relationship("User", back_populates="notifications")

    @property
    def metadata(self):
        """Getter for JSON metadata"""
        try:
            return json.loads(self.metadata_json)
        except Exception:
            return {}

    @metadata.setter
    def metadata(self, value):
        """Setter for JSON metadata"""
        self.metadata_json = json.dumps(value or {})


class FCMDevice(Base):
    __tablename__ = "fcm_devices"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    registration_id = Column(Text, unique=True, nullable=False)  # FCM Token
    device_id = Column(String(255), nullable=True)
    device_name = Column(String(255), nullable=True)
    type = Column(String(50), default="android")  # android, ios, web
    active = Column(Boolean, default=True)
    last_used = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    # Relationships
    user = relationship("User", back_populates="fcm_devices")
