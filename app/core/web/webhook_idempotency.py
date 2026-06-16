from app.core.cache.cache import get_redis_client


def claim_webhook_event(event_key: str, ttl_seconds: int = 86_400) -> bool:
    """Return True when this event is seen for the first time."""
    client = get_redis_client()
    return bool(client.set(f"webhook:processed:{event_key}", "1", nx=True, ex=ttl_seconds))
