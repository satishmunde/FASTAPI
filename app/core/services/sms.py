import httpx
from app.core.setup.config import settings
from app.core.observability.logging import get_logger

logger = get_logger(__name__)

class SMSService:
    """Core Infrastructure Service for sending SMS."""
    
    def __init__(self):
        self.fast2sms_api_key = getattr(settings, "FAST2SMS_API_KEY", None)

    def send_fast2sms(self, phone_number: str, text: str) -> bool:
        """Send a standard SMS using Fast2SMS."""
        if not self.fast2sms_api_key:
            logger.warning("Fast2SMS API key not configured. Skipping dispatch.", phone=phone_number)
            return True

        url = "https://www.fast2sms.com/dev/bulkV2"
        headers = {"authorization": self.fast2sms_api_key, "Content-Type": "application/x-www-form-urlencoded"}
        data = {
            "route": "q",
            "message": text,
            "language": "english",
            "flash": 0,
            "numbers": phone_number.replace("+91", "").strip()
        }

        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.post(url, headers=headers, data=data)
            response.raise_for_status()
            return bool(response.json().get("return"))
        except Exception as e:
            logger.error("Failed to send SMS", error=str(e), phone=phone_number)
            return False

sms_service = SMSService()
