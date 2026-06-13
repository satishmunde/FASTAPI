import hashlib
import hmac
from decimal import Decimal

import httpx

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class CashfreeClient:
    def __init__(self) -> None:
        self.app_id = settings.CASHFREE_APP_ID
        self.secret_key = settings.CASHFREE_SECRET_KEY
        self.api_url = settings.CASHFREE_API_URL
        self.env = settings.CASHFREE_ENV

    def _headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "x-api-version": "2023-08-01",
            "x-client-id": self.app_id,
            "x-client-secret": self.secret_key,
        }

    def create_order(
        self,
        order_id: str,
        amount: Decimal,
        customer_name: str,
        customer_phone: str,
        customer_email: str,
    ) -> dict:
        payload = {
            "order_id": order_id,
            "order_amount": float(amount),
            "order_currency": "INR",
            "customer_details": {
                "customer_id": customer_phone,
                "customer_name": customer_name,
                "customer_email": customer_email,
                "customer_phone": customer_phone,
            },
            "order_meta": {
                "return_url": f"{settings.COMPANY_WEBSITE}/payment/callback",
                "notify_url": f"{settings.COMPANY_WEBSITE}/api/payment/webhook",
            },
        }
        with httpx.Client(timeout=30.0) as client:
            response = client.post(f"{self.api_url}/orders", json=payload, headers=self._headers())
        if response.status_code in (200, 201):
            data = response.json()
            payment_link = None
            if data.get("payment_session_id"):
                base = (
                    "https://payments-test.cashfree.com"
                    if self.env == "sandbox"
                    else "https://payments.cashfree.com"
                )
                payment_link = f"{base}/order/#{data.get('payment_session_id')}"
            return {
                "success": True,
                "payment_session_id": data.get("payment_session_id"),
                "order_id": data.get("order_id"),
                "payment_link": payment_link,
            }
        logger.error("Cashfree order creation failed", status=response.status_code)
        return {"success": False, "error": f"Gateway responded with status {response.status_code}"}

    def verify_payment(self, order_id: str) -> dict:
        with httpx.Client(timeout=30.0) as client:
            response = client.get(f"{self.api_url}/orders/{order_id}", headers=self._headers())
        if response.status_code == 200:
            data = response.json()
            return {
                "success": True,
                "order_status": data.get("order_status"),
                "payment_status": data.get("payment_status", "PENDING"),
                "data": data,
            }
        return {"success": False, "error": "Failed to verify transaction status"}

    def initiate_refund(self, order_id: str, refund_amount: Decimal, refund_note: str) -> dict:
        payload = {"refund_amount": float(refund_amount), "refund_note": refund_note}
        with httpx.Client(timeout=30.0) as client:
            response = client.post(
                f"{self.api_url}/orders/{order_id}/refunds",
                json=payload,
                headers=self._headers(),
            )
        if response.status_code in (200, 201):
            data = response.json()
            return {
                "success": True,
                "refund_id": data.get("refund_id"),
                "refund_status": data.get("refund_status"),
            }
        return {"success": False, "error": "Failed to initiate refund transaction"}

    @staticmethod
    def generate_signature(data: dict) -> str:
        message = "".join(str(data[key]) for key in sorted(data.keys()))
        return hmac.new(
            settings.CASHFREE_SECRET_KEY.encode("utf-8"),
            message.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()


cashfree_client = CashfreeClient()
