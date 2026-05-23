import hmac
import hashlib
import requests
import logging
from decimal import Decimal
from app.core.config import settings

logger = logging.getLogger(__name__)


class CashfreeClient:
    def __init__(self):
        self.app_id = settings.CASHFREE_APP_ID
        self.secret_key = settings.CASHFREE_SECRET_KEY
        self.api_url = settings.CASHFREE_API_URL
        self.env = settings.CASHFREE_ENV

    def generate_signature(self, data: dict) -> str:
        """Generate HMAC signature for Cashfree API webhooks"""
        message = "".join([str(data[key]) for key in sorted(data.keys())])
        signature = hmac.new(
            self.secret_key.encode("utf-8"),
            message.encode("utf-8"),
            hashlib.sha256
        ).hexdigest()
        return signature

    def create_order(
        self,
        order_id: str,
        amount: Decimal,
        customer_name: str,
        customer_phone: str,
        customer_email: str
    ) -> dict:
        """Create a payment order with Cashfree"""
        logger.info(f"Initiating Cashfree PG order creation for order ID: {order_id}")
        
        cashfree_payload = {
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

        headers = {
            "Content-Type": "application/json",
            "x-api-version": "2023-08-01",
            "x-client-id": self.app_id,
            "x-client-secret": self.secret_key,
        }

        try:
            response = requests.post(
                f"{self.api_url}/orders",
                json=cashfree_payload,
                headers=headers,
                timeout=30
            )
            
            logger.info(f"Cashfree orders API responded with status {response.status_code}")
            
            if response.status_code in [200, 201]:
                data = response.json()
                payment_link = None
                if data.get("payment_session_id"):
                    base_url = "https://payments-test.cashfree.com" if self.env == "sandbox" else "https://payments.cashfree.com"
                    payment_link = f"{base_url}/order/#{data.get('payment_session_id')}"
                
                return {
                    "success": True,
                    "payment_session_id": data.get("payment_session_id"),
                    "order_id": data.get("order_id"),
                    "payment_link": payment_link,
                }
            else:
                logger.error(f"Cashfree Order creation failed: {response.text}")
                return {"success": False, "error": f"Gateway responded with status {response.status_code}"}
                
        except Exception as e:
            logger.exception(f"Unexpected cashfree order creation exception: {str(e)}")
            return {"success": False, "error": str(e)}

    def verify_payment(self, order_id: str) -> dict:
        """Verify payment status with Cashfree"""
        logger.info(f"Verifying Cashfree payment status for order: {order_id}")
        
        headers = {
            "x-api-version": "2023-08-01",
            "x-client-id": self.app_id,
            "x-client-secret": self.secret_key,
        }

        try:
            response = requests.get(
                f"{self.api_url}/orders/{order_id}",
                headers=headers,
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                return {
                    "success": True,
                    "order_status": data.get("order_status"),
                    "payment_status": data.get("payment_status", "PENDING"),
                    "data": data,
                }
            else:
                logger.error(f"Cashfree Order verification failed: {response.text}")
                return {"success": False, "error": "Failed to verify transaction status"}
                
        except Exception as e:
            logger.exception(f"Unexpected Cashfree payment verification exception: {str(e)}")
            return {"success": False, "error": str(e)}

    def initiate_refund(self, order_id: str, refund_amount: Decimal, refund_note: str = "Refund requested") -> dict:
        """Initiate a refund for a payment"""
        logger.info(f"Initiating Cashfree refund for order ID: {order_id} | Amount: {refund_amount}")
        
        refund_payload = {
            "refund_amount": float(refund_amount),
            "refund_note": refund_note,
        }

        headers = {
            "Content-Type": "application/json",
            "x-api-version": "2023-08-01",
            "x-client-id": self.app_id,
            "x-client-secret": self.secret_key,
        }

        try:
            response = requests.post(
                f"{self.api_url}/orders/{order_id}/refunds",
                json=refund_payload,
                headers=headers,
                timeout=30
            )
            
            if response.status_code in [200, 201]:
                data = response.json()
                return {
                    "success": True,
                    "refund_id": data.get("refund_id"),
                    "refund_status": data.get("refund_status"),
                }
            else:
                logger.error(f"Cashfree refund initiation failed: {response.text}")
                return {"success": False, "error": "Failed to initiate refund transaction"}
                
        except Exception as e:
            logger.exception(f"Unexpected Cashfree refund exception: {str(e)}")
            return {"success": False, "error": str(e)}


cashfree_client = CashfreeClient()
