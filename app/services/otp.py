import random
import logging
from app.core.redis import get_redis_client
from app.tasks.sms import send_sms_otp_task
from app.tasks.email import send_email_otp_task

logger = logging.getLogger(__name__)


class OTPService:
    def __init__(self):
        self.redis_client = get_redis_client()
        self.otp_expiry_seconds = 300  # 5 minutes

    def generate_otp(self) -> str:
        """Generate a secure 6-digit numeric OTP string"""
        return str(random.randint(100000, 999999))

    def create_and_send_sms_otp(self, phone_number: str) -> str:
        """Create, store in Redis, and enqueue SMS OTP task"""
        otp = self.generate_otp()
        redis_key = f"sms_otp:{phone_number}"
        
        # Store in Redis with expiration
        self.redis_client.setex(redis_key, self.otp_expiry_seconds, otp)
        logger.info(f"Stored SMS OTP in Redis for phone: {phone_number}")

        # Dispatch background Celery task
        send_sms_otp_task.delay(phone_number, otp)
        return otp

    def create_and_send_email_otp(self, email: str) -> str:
        """Create, store in Redis, and enqueue SMTP OTP task"""
        otp = self.generate_otp()
        redis_key = f"email_otp:{email}"
        
        # Store in Redis with expiration
        self.redis_client.setex(redis_key, self.otp_expiry_seconds, otp)
        logger.info(f"Stored Email OTP in Redis for email: {email}")

        # Dispatch background Celery task
        send_email_otp_task.delay(email, otp)
        return otp

    def verify_sms_otp(self, phone_number: str, otp_to_verify: str) -> bool:
        """Verify SMS OTP and delete on success to prevent reuse"""
        redis_key = f"sms_otp:{phone_number}"
        cached_otp = self.redis_client.get(redis_key)
        
        if not cached_otp:
            return False
            
        if cached_otp == otp_to_verify:
            self.redis_client.delete(redis_key)
            return True
            
        return False

    def verify_email_otp(self, email: str, otp_to_verify: str) -> bool:
        """Verify SMTP Email OTP and delete on success to prevent reuse"""
        redis_key = f"email_otp:{email}"
        cached_otp = self.redis_client.get(redis_key)
        
        if not cached_otp:
            return False
            
        if cached_otp == otp_to_verify:
            self.redis_client.delete(redis_key)
            return True
            
        return False


otp_service = OTPService()
