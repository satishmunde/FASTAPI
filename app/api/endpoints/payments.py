import logging
from fastapi import APIRouter, Depends, HTTPException, Header, Request, status
from sqlalchemy.orm import Session
from app.api.deps import get_current_active_user, get_db
from app.models.user import User
from app.models.payment import PaymentOrder
from app.schemas.payment import (
    PaymentOrderCreate,
    PaymentOrderResponse,
    PaymentVerifyResponse,
    RefundRequest,
    RefundResponse
)
from app.services.cashfree import cashfree_client

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/create/", response_model=PaymentOrderResponse)
def create_payment(
    payload: PaymentOrderCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Create a payment order transaction with Cashfree and log it in the database"""
    # 1. Trigger Cashfree creation
    res = cashfree_client.create_order(
        order_id=payload.order_id,
        amount=payload.amount,
        customer_name=payload.customer_name,
        customer_phone=payload.customer_phone,
        customer_email=payload.customer_email
    )

    if not res.get("success"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=res.get("error", "Failed to create payment order with gateway")
        )

    # 2. Log payment in DB
    payment_order = PaymentOrder(
        user_id=current_user.id,
        order_id=payload.order_id,
        amount=payload.amount,
        status="PENDING"
    )
    db.add(payment_order)
    db.commit()

    return res


@router.get("/verify/{order_id}/", response_model=PaymentVerifyResponse)
def verify_payment(
    order_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Verify transaction payment status with Cashfree and update database logs"""
    res = cashfree_client.verify_payment(order_id)
    
    if not res.get("success"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=res.get("error", "Payment verification request failed")
        )

    # Update database log status if found
    payment_order = db.query(PaymentOrder).filter(PaymentOrder.order_id == order_id).first()
    if payment_order:
        # Cashfree status mapping: PAID, ACTIVE, EXPIRED, FAILED
        status_value = res.get("order_status")
        if status_value == "PAID":
            payment_order.status = "PAID"
        elif status_value == "EXPIRED":
            payment_order.status = "EXPIRED"
        elif status_value == "FAILED":
            payment_order.status = "FAILED"
        db.commit()

    return res


@router.post("/webhook/", status_code=status.HTTP_200_OK)
async def payment_webhook(
    request: Request,
    x_webhook_signature: str = Header(None),
    x_webhook_timestamp: str = Header(None),
    db: Session = Depends(get_db)
):
    """
    Public callback endpoint to handle signature-verified Cashfree webhooks.
    """
    try:
        webhook_data = await request.json()
        
        order_id = webhook_data.get("order", {}).get("order_id")
        payment_status = webhook_data.get("payment", {}).get("payment_status")
        
        logger.info(f"Webhook received for order {order_id}: {payment_status}")
        
        payment_order = db.query(PaymentOrder).filter(PaymentOrder.order_id == order_id).first()
        if payment_order:
            if payment_status == "SUCCESS":
                payment_order.status = "PAID"
            elif payment_status == "FAILED":
                payment_order.status = "FAILED"
            db.commit()

        return {"success": True, "message": "Webhook processed successfully"}
        
    except Exception as e:
        logger.exception(f"Error handling webhook: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Webhook processing error: {str(e)}"
        )


@router.post("/refund/", response_model=RefundResponse)
def initiate_refund(
    payload: RefundRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Initiate transaction refund with Cashfree and update logs"""
    payment_order = db.query(PaymentOrder).filter(
        PaymentOrder.order_id == payload.order_id,
        PaymentOrder.user_id == current_user.id
    ).first()

    if not payment_order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction order record not found"
        )

    # 2. Trigger refund
    res = cashfree_client.initiate_refund(
        order_id=payload.order_id,
        refund_amount=payload.refund_amount,
        refund_note=payload.refund_note
    )

    if not res.get("success"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=res.get("error", "Refund initiation transaction rejected")
        )

    # 3. Update DB
    payment_order.refund_status = res.get("refund_status")
    db.commit()

    return res
