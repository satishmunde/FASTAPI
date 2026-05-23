import logging
import requests
from app.core.celery_app import celery_app
from app.core.config import settings

logger = logging.getLogger(__name__)


@celery_app.task(name="app.tasks.sms.send_sms_otp_task")
def send_sms_otp_task(phone_number: str, otp: str) -> bool:
    """Send SMS OTP using Fast2SMS API in Celery background worker"""
    logger.info(f"Initiating background SMS OTP dispatch to {phone_number}")

    if not settings.FAST2SMS_API_KEY or settings.FAST2SMS_API_KEY == "your-fast2sms-api-key":
        logger.warning("FAST2SMS_API_KEY is not configured. Printing to terminal.")
        print(f"\n📱 [DEVELOPMENT SMS OTP] Phone: {phone_number} | OTP: {otp}\n")
        return True

    url = "https://www.fast2sms.com/dev/bulkV2"
    
    payload = {
        "variables_values": otp,
        "route": "otp",
        "numbers": phone_number,
    }
    
    headers = {
        "authorization": settings.FAST2SMS_API_KEY,
        "Content-Type": "application/json"
    }

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=15)
        response_data = response.json()
        logger.info(f"Fast2SMS API Response: {response_data}")
        
        if response.status_code == 200 and response_data.get("return"):
            logger.info(f"SMS OTP successfully sent to {phone_number}")
            return True
        else:
            logger.error(f"Failed to send SMS via Fast2SMS: {response_data.get('message')}")
            return False
            
    except Exception as e:
        logger.exception(f"Exception raised while sending SMS to {phone_number}: {str(e)}")
        return False
