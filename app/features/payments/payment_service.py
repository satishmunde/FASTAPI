from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.webhook_idempotency import claim_webhook_event
from app.core.webhooks import verify_cashfree_webhook_signature
from app.features.payments.models import PaymentOrder
from app.features.payments.repository import PaymentOrderRepository
from app.features.payments.schemas import PaymentOrderCreate, RefundRequest
from app.features.payments.service import cashfree_client
from app.features.users.models import User
from app.core.logging import get_logger

logger = get_logger(__name__)


class PaymentService:
    def __init__(self, db: Session) -> None:
        self.orders = PaymentOrderRepository(db)

    def create_order(self, user: User, payload: PaymentOrderCreate) -> dict:
        """Create payment order: persist PENDING locally first, then call gateway (G-ARCH-05)."""
        # Step 1: Persist local record in PENDING state BEFORE calling gateway
        order = PaymentOrder(
            user_id=user.id,
            order_id=payload.order_id,
            amount=payload.amount,
            status="PENDING",
        )
        self.orders.add(order)
        self.orders.commit()

        # Step 2: Call gateway
        result = cashfree_client.create_order(
            order_id=payload.order_id,
            amount=payload.amount,
            customer_name=payload.customer_name,
            customer_phone=payload.customer_phone,
            customer_email=payload.customer_email,
        )

        # Step 3: Handle gateway failure
        if not result.get("success"):
            # Mark as FAILED but keep record for audit
            order.status = "FAILED"
            order.gateway_error = result.get("error", "Gateway error")
            self.orders.commit()
            raise HTTPException(status_code=400, detail=result.get("error", "Payment creation failed"))

        # Step 4: Update with gateway metadata
        order.gateway_order_id = result.get("order_id")
        order.payment_session_id = result.get("payment_session_id")
        self.orders.commit()
        return result

    def verify_order(self, user: User, order_id: str) -> dict:
        """Verify a payment order, scoped to the requesting user (IDOR protection)."""
        # First check if order belongs to user - prevents IDOR
        payment_order = self.orders.get_for_user(order_id, user.id)
        if not payment_order:
            raise HTTPException(status_code=404, detail="Order not found")

        result = cashfree_client.verify_payment(order_id)
        if not result.get("success"):
            raise HTTPException(status_code=400, detail=result.get("error", "Verification failed"))

        status_value = result.get("order_status")
        if status_value == "PAID":
            payment_order.status = "PAID"
        elif status_value == "EXPIRED":
            payment_order.status = "EXPIRED"
        elif status_value == "FAILED":
            payment_order.status = "FAILED"
        self.orders.commit()
        return result

    def process_webhook(
        self,
        body_text: str,
        signature: str,
        timestamp: str,
        webhook_data: dict,
    ) -> dict:
        if not verify_cashfree_webhook_signature(body_text, signature, timestamp):
            raise HTTPException(status_code=401, detail="Invalid webhook signature")

        order_id = webhook_data.get("order", {}).get("order_id")
        payment_status = webhook_data.get("payment", {}).get("payment_status")
        event_key = f"{order_id}:{payment_status}:{timestamp}"
        if not claim_webhook_event(event_key):
            logger.info("Duplicate webhook ignored", event_key=event_key)
            return {"success": True, "message": "Webhook already processed"}

        payment_order = self.orders.get_by_order_id(order_id)
        if payment_order:
            if payment_status == "SUCCESS":
                payment_order.status = "PAID"
            elif payment_status == "FAILED":
                payment_order.status = "FAILED"
            self.orders.commit()
        return {"success": True, "message": "Webhook processed successfully"}

    def refund(self, user: User, payload: RefundRequest) -> dict:
        payment_order = self.orders.get_for_user(payload.order_id, user.id)
        if not payment_order:
            raise HTTPException(status_code=404, detail="Transaction order record not found")

        result = cashfree_client.initiate_refund(
            order_id=payload.order_id,
            refund_amount=payload.refund_amount,
            refund_note=payload.refund_note or "Refund requested",
        )
        if not result.get("success"):
            raise HTTPException(status_code=400, detail=result.get("error", "Refund rejected"))

        payment_order.refund_status = result.get("refund_status")
        self.orders.commit()
        return result


def get_payment_service(db: Session = Depends(get_db)) -> PaymentService:
    return PaymentService(db)
