import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, String
from sqlalchemy.orm import declarative_mixin

@declarative_mixin
class TimestampMixin:
    """Provides created_at and updated_at timestamps."""
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

@declarative_mixin
class UUIDMixin:
    """Provides a UUID primary key."""
    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

# Import OutboxEvent so it is registered with Base
