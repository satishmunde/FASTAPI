from app.core.cache import get_redis_client
from app.core.logging import get_logger
from app.core.security import generate_otp, hash_otp
from app.features.auth.tasks import send_sms_otp_task

logger = get_logger(__name__)


class OTPService:
    def __init__(self) -> None:
        self.redis_client = get_redis_client()
        self.otp_expiry_seconds = 300
        self.max_attempts = 5
        self.lockout_seconds = 900  # 15 minutes

    def _attempts_key(self, phone_number: str) -> str:
        return f"otp_attempts:{phone_number}"

    def _is_locked_out(self, phone_number: str) -> bool:
        """Check if phone number is temporarily locked due to failed attempts."""
        key = self._attempts_key(phone_number)
        attempts = self.redis_client.get(key)
        if attempts and int(attempts) >= self.max_attempts:
            return True
        return False

    def _record_failed_attempt(self, phone_number: str) -> None:
        """Increment failed attempt counter for phone number."""
        key = self._attempts_key(phone_number)
        pipe = self.redis_client.pipeline()
        pipe.incr(key)
        pipe.expire(key, self.lockout_seconds)
        results = pipe.execute()
        attempts = int(results[0])
        if attempts >= self.max_attempts:
            logger.warning("OTP locked out due to failed attempts", phone_number=phone_number, attempts=attempts)

    def _clear_attempts(self, phone_number: str) -> None:
        """Clear failed attempts after successful verification."""
        self.redis_client.delete(self._attempts_key(phone_number))

    def create_and_send_sms_otp(self, phone_number: str) -> bool:
        """Generate and queue OTP. Returns False if number is locked out."""
        if self._is_locked_out(phone_number):
            logger.warning("OTP request rejected - locked out", phone_number=phone_number)
            return False

        otp = generate_otp()
        redis_key = f"sms_otp:{phone_number}"
        self.redis_client.setex(redis_key, self.otp_expiry_seconds, hash_otp(otp))
        logger.info("Stored hashed SMS OTP", phone_number=phone_number)
        send_sms_otp_task.delay(phone_number, otp)
        return True

    def verify_sms_otp(self, phone_number: str, otp_to_verify: str) -> bool:
        """Verify OTP with brute-force protection."""
        if self._is_locked_out(phone_number):
            logger.warning("OTP verify rejected - locked out", phone_number=phone_number)
            return False

        redis_key = f"sms_otp:{phone_number}"
        cached_hash = self.redis_client.get(redis_key)
        if not cached_hash or cached_hash != hash_otp(otp_to_verify):
            self._record_failed_attempt(phone_number)
            return False

        self.redis_client.delete(redis_key)
        self._clear_attempts(phone_number)
        return True


otp_service = OTPService()
