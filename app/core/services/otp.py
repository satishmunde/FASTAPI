from app.core.cache.cache import get_redis_client
from app.core.observability.logging import get_logger
import random
import hashlib

logger = get_logger(__name__)

class OTPService:
    """
    Generic Core Infrastructure Service for generating and verifying OTPs.
    Can be used for SMS, Email, Employee Pin, or Order Verification.
    """
    def __init__(self) -> None:
        self.redis_client = get_redis_client()
        self.max_attempts = 5
        self.lockout_seconds = 900  # 15 minutes

    def _hash_otp(self, otp: str) -> str:
        return hashlib.sha256(otp.encode()).hexdigest()

    def generate_numeric_otp(self, length: int = 4) -> str:
        """Generates a random numeric string."""
        return "".join([str(random.randint(0, 9)) for _ in range(length)])

    def _attempts_key(self, identifier: str, channel: str) -> str:
        return f"otp_attempts:{channel}:{identifier}"

    def _is_locked_out(self, identifier: str, channel: str) -> bool:
        key = self._attempts_key(identifier, channel)
        attempts = self.redis_client.get(key)
        return bool(attempts and int(attempts) >= self.max_attempts)

    def _record_failed_attempt(self, identifier: str, channel: str) -> None:
        key = self._attempts_key(identifier, channel)
        pipe = self.redis_client.pipeline()
        pipe.incr(key)
        pipe.expire(key, self.lockout_seconds)
        attempts = int(pipe.execute()[0])
        if attempts >= self.max_attempts:
            logger.warning("OTP locked out", identifier=identifier, channel=channel)

    def _clear_attempts(self, identifier: str, channel: str) -> None:
        self.redis_client.delete(self._attempts_key(identifier, channel))

    def create_otp(self, identifier: str, channel: str, length: int = 4, expiry_seconds: int = 300) -> str | None:
        """
        Creates and stores an OTP. Returns the plain OTP for dispatch, 
        or None if the user is currently locked out.
        """
        if self._is_locked_out(identifier, channel):
            return None

        otp = self.generate_numeric_otp(length)
        redis_key = f"otp:{channel}:{identifier}"
        self.redis_client.setex(redis_key, expiry_seconds, self._hash_otp(otp))
        return otp

    def verify_otp(self, identifier: str, channel: str, otp_to_verify: str) -> bool:
        """Verifies the given OTP against Valkey. Prevents brute force."""
        if self._is_locked_out(identifier, channel):
            return False

        redis_key = f"otp:{channel}:{identifier}"
        cached_hash = self.redis_client.get(redis_key)
        
        if not cached_hash or cached_hash != self._hash_otp(otp_to_verify):
            self._record_failed_attempt(identifier, channel)
            return False

        self.redis_client.delete(redis_key)
        self._clear_attempts(identifier, channel)
        return True

otp_service = OTPService()
