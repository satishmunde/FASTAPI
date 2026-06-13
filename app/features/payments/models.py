from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import relationship

from app.core.database import Base


class PaymentOrder(Base):
    __tablename__ = "payment_orders"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    order_id = Column(String(100), unique=True, index=True, nullable=False)
    gateway_order_id = Column(String(100), nullable=True)
    payment_session_id = Column(String(100), nullable=True)
    amount = Column(Numeric(10, 2), nullable=False)
    status = Column(String(50), default="PENDING")
    refund_status = Column(String(50), nullable=True)
    gateway_error = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    user = relationship("User", back_populates="payments")
