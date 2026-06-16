from sqlalchemy import Column, String, DateTime, Text, Integer, Boolean
from datetime import datetime, timezone
from app.core.db.database import Base

class OutboxEvent(Base):
    __tablename__ = "outbox_events"
    
    id = Column(Integer, primary_key=True, index=True)
    subject = Column(String(255), index=True, nullable=False)
    payload = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    processed = Column(Boolean, default=False, index=True, nullable=False)
