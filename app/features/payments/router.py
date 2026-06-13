from fastapi import APIRouter, Depends, Header, Request, status

from app.core.deps import get_current_active_user
from app.features.payments.payment_service import PaymentService, get_payment_service
from app.features.payments.schemas import (
    PaymentOrderCreate,
    PaymentOrderResponse,
    PaymentVerifyResponse,
    RefundRequest,
    RefundResponse,
)
from app.features.users.models import User

router = APIRouter()


@router.post("/create/", response_model=PaymentOrderResponse)
def create_payment(
    payload: PaymentOrderCreate,
    current_user: User = Depends(get_current_active_user),
    service: PaymentService = Depends(get_payment_service),
):
    return service.create_order(current_user, payload)


@router.get("/verify/{order_id}/", response_model=PaymentVerifyResponse)
def verify_payment(
    order_id: str,
    current_user: User = Depends(get_current_active_user),
    service: PaymentService = Depends(get_payment_service),
):
    return service.verify_order(current_user, order_id)


@router.post("/webhook/", status_code=status.HTTP_200_OK)
async def payment_webhook(
    request: Request,
    x_webhook_signature: str | None = Header(None),
    x_webhook_timestamp: str | None = Header(None),
    service: PaymentService = Depends(get_payment_service),
):
    body = await request.body()
    body_text = body.decode("utf-8")
    webhook_data = await request.json()
    return service.process_webhook(
        body_text,
        x_webhook_signature or "",
        x_webhook_timestamp or "",
        webhook_data,
    )


@router.post("/refund/", response_model=RefundResponse)
def initiate_refund(
    payload: RefundRequest,
    current_user: User = Depends(get_current_active_user),
    service: PaymentService = Depends(get_payment_service),
):
    return service.refund(current_user, payload)
