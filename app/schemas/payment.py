from datetime import datetime
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field
from decimal import Decimal


class PaymentOrderCreate(BaseModel):
    order_id: str
    amount: Decimal = Field(..., gt=0)
    customer_name: str
    customer_phone: str
    customer_email: str


class PaymentOrderResponse(BaseModel):
    success: bool
    payment_session_id: Optional[str] = None
    order_id: str
    payment_link: Optional[str] = None
    error: Optional[str] = None


class PaymentVerifyResponse(BaseModel):
    success: bool
    order_status: str  # ACTIVE, PAID, EXPIRED
    payment_status: str  # SUCCESS, FAILED, PENDING
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class RefundRequest(BaseModel):
    order_id: str
    refund_amount: Decimal = Field(..., gt=0)
    refund_note: Optional[str] = "Refund requested"


class RefundResponse(BaseModel):
    success: bool
    refund_id: Optional[str] = None
    refund_status: Optional[str] = None
    error: Optional[str] = None
