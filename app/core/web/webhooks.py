import hmac
import hashlib
import time

from app.core.setup.config import settings


def verify_cashfree_webhook_signature(payload: str, signature: str, timestamp: str) -> bool:
    """Verify Cashfree webhook signature with timestamp skew check (G-SEC-06)."""
    if not signature or not settings.CASHFREE_SECRET_KEY:
        return False

    # Timestamp skew check - reject webhooks older than 5 minutes
    if timestamp:
        try:
            ts = int(timestamp)
            now = int(time.time())
            if abs(now - ts) > 300:  # 5 minute tolerance
                return False
        except (ValueError, TypeError):
            return False

    message = f"{timestamp}{payload}"
    expected = hmac.new(
        settings.CASHFREE_SECRET_KEY.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)
