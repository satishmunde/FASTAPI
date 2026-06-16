from sqlalchemy import text

from app.core.cache.cache import get_redis_client
from app.core.db.database import engine


def check_database() -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def check_redis() -> bool:
    try:
        return bool(get_redis_client().ping())
    except Exception:
        return False
