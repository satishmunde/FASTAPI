"""Performance optimization utilities for FastAPI.

Provides:
- Response caching with Redis
- Database query optimization helpers
- Async batch operations
- Connection pooling configuration
- Response compression
"""

import functools
import gzip
import hashlib
import json
from typing import Callable, Optional

from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.cache.cache import get_redis_client
from app.core.setup.config import settings
from app.core.observability.logging import get_logger

logger = get_logger(__name__)


class ResponseCache:
    """HTTP response caching with Redis."""

    def __init__(self, ttl: int = 300):
        self.ttl = ttl
        self.redis = None

    def _get_redis(self):
        if self.redis is None:
            try:
                self.redis = get_redis_client()
            except Exception:
                return None
        return self.redis

    def _generate_key(self, request: Request) -> str:
        """Generate cache key from request."""
        # Include method, path, query params, and auth token hash
        token = request.headers.get("authorization", "")
        key_data = f"{request.method}:{request.url.path}:{str(request.query_params)}:{hashlib.sha256(token.encode()).hexdigest()[:16]}"
        return f"http_cache:{hashlib.sha256(key_data.encode()).hexdigest()}"

    def get(self, request: Request) -> Optional[dict]:
        """Get cached response."""
        if request.method != "GET":
            return None

        redis = self._get_redis()
        if not redis:
            return None

        key = self._generate_key(request)
        cached = redis.get(key)

        if cached:
            try:
                return json.loads(cached)
            except json.JSONDecodeError:
                return None
        return None

    def set(self, request: Request, response: dict, ttl: Optional[int] = None) -> bool:
        """Cache response."""
        if request.method != "GET":
            return False

        redis = self._get_redis()
        if not redis:
            return False

        key = self._generate_key(request)
        try:
            redis.setex(key, ttl or self.ttl, json.dumps(response))
            return True
        except Exception as e:
            logger.error("Failed to cache response", error=str(e))
            return False

    def invalidate(self, pattern: str) -> int:
        """Invalidate cache by pattern."""
        redis = self._get_redis()
        if not redis:
            return 0

        keys = redis.keys(f"http_cache:*{pattern}*")
        if keys:
            return redis.delete(*keys)
        return 0


# Global cache instance
cache = ResponseCache(ttl=300)


def cached(ttl: int = 300, key_prefix: Optional[str] = None):
    """Decorator to cache endpoint responses.

    Usage:
        @router.get("/items")
        @cached(ttl=60)
        async def list_items():
            return {"items": [...]}
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            # Try to find request in args/kwargs
            request = None
            for arg in args:
                if isinstance(arg, Request):
                    request = arg
                    break
            if not request:
                for v in kwargs.values():
                    if isinstance(v, Request):
                        request = v
                        break

            if request:
                # Try cache
                cached_response = cache.get(request)
                if cached_response:
                    return JSONResponse(
                        content=cached_response.get("content"),
                        status_code=cached_response.get("status_code", 200),
                        headers={"X-Cache": "HIT"},
                    )

            # Execute function
            response = await func(*args, **kwargs)

            # Cache if it's a JSON response
            if request and isinstance(response, JSONResponse):
                cache.set(
                    request,
                    {
                        "content": json.loads(response.body.decode()),
                        "status_code": response.status_code,
                    },
                    ttl=ttl,
                )

            return response

        return wrapper
    return decorator


def compress_response(data: dict, min_size: int = 1000) -> tuple[bytes, bool]:
    """Compress response data if above threshold.

    Returns:
        Tuple of (data, is_compressed)
    """
    json_data = json.dumps(data).encode()

    if len(json_data) >= min_size:
        compressed = gzip.compress(json_data, compresslevel=6)
        if len(compressed) < len(json_data):
            return compressed, True

    return json_data, False


class BatchProcessor:
    """Batch process operations for efficiency."""

    def __init__(self, batch_size: int = 100):
        self.batch_size = batch_size
        self._queue: list[dict] = []

    def add(self, item: dict) -> list[dict]:
        """Add item and return batch if full."""
        self._queue.append(item)
        if len(self._queue) >= self.batch_size:
            return self.flush()
        return []

    def flush(self) -> list[dict]:
        """Get all pending items and clear queue."""
        items = self._queue.copy()
        self._queue.clear()
        return items


class QueryOptimizer:
    """Database query optimization helpers."""

    @staticmethod
    def apply_pagination(query, skip: int = 0, limit: int = 100, max_limit: int = 1000):
        """Apply safe pagination to query."""
        limit = min(limit, max_limit)
        return query.offset(skip).limit(limit)

    @staticmethod
    def eager_load(query, *relationships):
        """Apply eager loading to prevent N+1 queries."""
        from sqlalchemy.orm import joinedload

        for rel in relationships:
            query = query.options(joinedload(rel))
        return query

    @staticmethod
    def count_only(query):
        """Get count without loading all results."""
        from sqlalchemy import func

        return query.with_entities(func.count()).scalar()


class ConnectionPoolConfig:
    """Database connection pool configuration."""

    @staticmethod
    def get_engine_args():
        """Get optimized engine arguments for PostgreSQL."""
        return {
            "pool_size": 10,
            "max_overflow": 20,
            "pool_timeout": 30,
            "pool_recycle": 3600,
            "pool_pre_ping": True,
        }

    @staticmethod
    def get_async_engine_args():
        """Get optimized engine arguments for async."""
        return {
            "pool_size": 10,
            "max_overflow": 20,
            "pool_timeout": 30,
            "pool_recycle": 3600,
            "pool_pre_ping": True,
            "echo": settings.DEBUG,
        }


class RateLimitByUser:
    """User-based rate limiting (more granular than IP)."""

    def __init__(self, requests_per_minute: int = 60):
        self.requests_per_minute = requests_per_minute
        self.redis = None

    def _get_redis(self):
        if self.redis is None:
            try:
                self.redis = get_redis_client()
            except Exception:
                return None
        return self.redis

    def is_allowed(self, user_id: str) -> bool:
        """Check if user is within rate limit."""
        redis = self._get_redis()
        if not redis:
            return True  # Fail open

        key = f"ratelimit:user:{user_id}:{self._current_minute()}"
        current = redis.incr(key)

        if current == 1:
            redis.expire(key, 60)

        return current <= self.requests_per_minute

    def _current_minute(self) -> int:
        """Get current minute timestamp."""
        import time
        return int(time.time()) // 60


# Performance monitoring decorator
def timed(name: Optional[str] = None):
    """Decorator to measure function execution time.

    Usage:
        @timed("database_query")
        async def get_user(user_id: int):
            ...
    """
    def decorator(func: Callable) -> Callable:
        import time

        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            start = time.time()
            try:
                return await func(*args, **kwargs)
            finally:
                duration = time.time() - start
                func_name = name or func.__name__
                logger.info(
                    "performance_metric",
                    function=func_name,
                    duration_ms=round(duration * 1000, 2),
                )

        return wrapper
    return decorator