import json
from app.core.observability.logging import get_logger
from app.core.setup.container import container

logger = get_logger(__name__)

class AuthOTPService:
    """Handles Auth-specific OTP operations, delegating to the generic Core OTP service."""
    def __init__(self) -> None:
        pass

    def create_and_send_otp(self, identifier: str) -> bool:
        """Generate and queue Auth OTP."""
        channel = "auth_email" if "@" in identifier else "auth_sms"
        otp = container.otp.create_otp(identifier=identifier, channel=channel, length=4)
        if not otp:
            logger.warning("Auth OTP request rejected - locked out", identifier=identifier)
            return False

        logger.info("Stored OTP for dispatch", identifier=identifier)
        
        # Publish to NATS
        import asyncio
        payload = json.dumps({"identifier": identifier, "otp": otp, "channel": channel}).encode()
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(container.nats.js_publish("auth.otp.send", payload))
        except RuntimeError:
            pass # No event loop
            
        return True

    def verify_otp(self, identifier: str, otp_to_verify: str) -> bool:
        """Verify Auth OTP."""
        channel = "auth_email" if "@" in identifier else "auth_sms"
        is_valid = container.otp.verify_otp(identifier=identifier, channel=channel, otp_to_verify=otp_to_verify)
        if not is_valid:
            logger.warning("Auth OTP verify failed", identifier=identifier)
        return is_valid

otp_service = AuthOTPService()
