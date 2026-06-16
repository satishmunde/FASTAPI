import asyncio
import functools
from typing import Any, Callable
from app.core.cache.service import cache_service

def cache_response(
    prefix: str, 
    ttl: int = 3600, 
    prevent_stampede: bool = True, 
    background_refresh: bool = False,
    refresh_threshold: float = 0.8,
    service=cache_service
):
    """
    ✅ PLUG & PLAY: Caching Decorator
    Provides Cache Stampede Protection and Probabilistic Early Refresh.
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            raw_key = f"{func.__name__}:{args}:{kwargs}"
            cache_key = service.shorten_key(prefix, raw_key)
            
            # Helper to execute and cache
            async def _execute_and_cache() -> Any:
                res = await func(*args, **kwargs)
                if res is not None:
                    # Storing a tuple with insertion time to allow Probabilistic Early Refresh
                    import time
                    payload = {"data": res, "inserted_at": time.time(), "ttl": ttl}
                    await service.set(cache_key, payload, ex=ttl)
                return res

            cached_payload = await service.get(cache_key)
            
            if cached_payload is not None:
                # Early Probabilistic Refresh (Thundering Herd Protection)
                import time
                age = time.time() - cached_payload.get("inserted_at", time.time())
                if background_refresh and age > (ttl * refresh_threshold):
                    # Refresh in background, serve stale data instantly
                    asyncio.create_task(_execute_and_cache())
                
                return cached_payload.get("data")
                
            # Cache Miss
            if prevent_stampede:
                # SingleFlight: Multiple concurrent requests wait for a single DB execution
                return await service.singleflight(cache_key, _execute_and_cache)
            else:
                return await _execute_and_cache()
                
        return wrapper
    return decorator
