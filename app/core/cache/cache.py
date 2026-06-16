import redis

from app.core.setup.config import settings

# Python redis client connects flawlessly to Valkey
valkey_client = redis.from_url(settings.VALKEY_URL, decode_responses=True)

# Backward compatibility aliases
redis_client = valkey_client

def get_valkey_client() -> redis.Redis:
    return valkey_client  # type: ignore

def get_redis_client() -> redis.Redis:
    return get_valkey_client()
