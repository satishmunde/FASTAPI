import json

from app.core.observability.logging import get_logger
from app.core.setup.container import container

logger = get_logger(__name__)

async def handle_sms_otp_event(msg):
    """NATS JetStream consumer for Auth OTPs (SMS or Email)."""
    try:
        data = json.loads(msg.data.decode())
        identifier = data.get("identifier") or data.get("phone_number")
        otp = data.get("otp")
        channel = data.get("channel", "auth_sms")
        
        if channel == "auth_email":
            _process_email(identifier, otp)
        else:
            _process_sms(identifier, otp)
        await msg.ack()
    except Exception as e:
        logger.error("Failed processing OTP event", error=str(e))
        # Wait before NATS redelivers
        await msg.nak(delay=5.0)

def _process_email(email: str, otp: str) -> bool:
    logger.info("Dispatching Email OTP via Core Email Service", email=email)
    subject = "Your DineFlow Login Code"
    html_body = f"<p>Your DineFlow verification code is <strong>{otp}</strong>.</p><p>It expires in 5 minutes.</p>"
    return container.email.send_sync(email, subject, html_body)

def _process_sms(phone_number: str, otp: str) -> bool:
    logger.info("Dispatching SMS OTP via Core SMS Service", phone_number=phone_number)
    text = f"Your DineFlow verification code is {otp}. It expires in 5 minutes."
    return container.sms.send_fast2sms(phone_number, text)

async def start_auth_consumers():
    """Register NATS consumers for Auth."""
    if not container.nats.is_connected():
        return
    
    # Create stream if not exists
    try:
        await container.nats.js.add_stream(name="AUTH", subjects=["auth.*"]) # type: ignore
    except Exception:
        pass # Already exists
        
    await container.nats.push_subscribe(
        subject="auth.otp.send",
        queue_group="auth_workers",
        callback=handle_sms_otp_event
    )
