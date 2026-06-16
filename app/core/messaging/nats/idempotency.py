from app.core.cache.service import cache_service


class IdempotencyMixin:
    """
    Enterprise Idempotency Engine.
    Leverages Valkey to strictly prevent duplicate events from processing twice.
    """

    async def is_duplicate(self, event_id: str, ttl_seconds: int = 86400) -> bool:
        """
        Checks Valkey if this event_id has already been processed.
        If not, records it. Returns True if duplicate.
        """
        # If cache is down, we must fail open to avoid complete system halt,
        # but Valkey circuit breakers handle this gracefully.
        key = f"idemp:{event_id}"

        # SET NX returns True if set, False if already exists
        is_new = await cache_service.client_write.set(key, b"1", nx=True, ex=ttl_seconds)
        return not is_new
