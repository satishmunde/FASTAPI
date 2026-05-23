import jwt
from datetime import datetime, timedelta, timezone
from typing import Any, Union
from passlib.context import CryptContext
from app.core.config import settings
from app.core.redis import get_redis_client

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

ALGORITHM = "HS256"


def get_password_hash(password: str) -> str:
    """Hash the plain password using bcrypt context"""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify raw password matches the database hash"""
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(subject: Union[str, Any], expires_delta: timedelta = None) -> str:
    """Generate JWT access token"""
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.JWT_ACCESS_TOKEN_LIFETIME)
    
    to_encode = {"exp": expire, "sub": str(subject), "type": "access"}
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def create_refresh_token(subject: Union[str, Any], expires_delta: timedelta = None) -> str:
    """Generate JWT refresh token"""
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.JWT_REFRESH_TOKEN_LIFETIME)
        
    to_encode = {"exp": expire, "sub": str(subject), "type": "refresh"}
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def blacklist_token(token: str, expires_in_seconds: int = 86400) -> None:
    """Store JWT in Redis blacklist to immediately block it"""
    redis_client = get_redis_client()
    redis_key = f"blacklisted_token:{token}"
    redis_client.setex(redis_key, expires_in_seconds, "true")


def is_token_blacklisted(token: str) -> bool:
    """Check if token exists in Redis blacklist"""
    redis_client = get_redis_client()
    redis_key = f"blacklisted_token:{token}"
    return redis_client.exists(redis_key) > 0
