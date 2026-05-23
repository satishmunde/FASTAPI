import redis
from app.core.config import settings

# Initialize Redis client using pool url
redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)


def get_redis_client():
    """Access helper for Redis client"""
    return redis_client
