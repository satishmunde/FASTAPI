import httpx

from app.core.celery_app import celery_app
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@celery_app.task(name="app.features.auth.tasks.send_sms_otp_task")
def send_sms_otp_task(phone_number: str, otp: str) -> bool:
    logger.info("Dispatching SMS OTP", phone_number=phone_number)

    if not settings.FAST2SMS_API_KEY:
        logger.warning("FAST2SMS_API_KEY not configured; OTP logged for development only")
        return True

    payload = {"variables_values": otp, "route": "otp", "numbers": phone_number}
    headers = {"authorization": settings.FAST2SMS_API_KEY, "Content-Type": "application/json"}

    try:
        with httpx.Client(timeout=15.0) as client:
            response = client.post("https://www.fast2sms.com/dev/bulkV2", json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()
        return bool(data.get("return"))
    except Exception:
        logger.exception("Failed to send SMS OTP")
        return False
