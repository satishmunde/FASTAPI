from functools import lru_cache
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_ignore_empty=True,
        extra="ignore",
    )

    DEBUG: bool = False
    SECRET_KEY: str = Field(..., min_length=32)
    PROJECT_NAME: str = "DineFlow"
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    DATABASE_URL: str = "sqlite:///./sql_app.db"

    VALKEY_URL: str = "redis://localhost:6379/0"  # Valkey uses the redis:// protocol for standard client compatibility
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    NATS_URL: str = "nats://localhost:4222"

    EMAIL_HOST: str = "smtp.gmail.com"
    EMAIL_PORT: int = 587
    EMAIL_USE_TLS: bool = True
    EMAIL_HOST_USER: str = ""
    EMAIL_HOST_PASSWORD: str = ""
    DEFAULT_FROM_EMAIL: str = ""

    FAST2SMS_API_KEY: str = ""
    FAST2SMS_SENDER_ID: str = "SENDER"

    FIREBASE_SERVICE_ACCOUNT_FILE: str = ""
    FIREBASE_PROJECT_ID: str = ""

    JWT_SECRET_KEY: str = Field(..., min_length=32)
    JWT_ACCESS_TOKEN_LIFETIME: int = 5
    JWT_REFRESH_TOKEN_LIFETIME: int = 1440

    COMPANY_NAME: str = "DineFlow"
    COMPANY_EMAIL: str = "support@dineflow.com"
    COMPANY_PHONE: str = ""
    COMPANY_WEBSITE: str = "https://example.com"

    CASHFREE_APP_ID: str = ""
    CASHFREE_SECRET_KEY: str = ""
    CASHFREE_API_URL: str = "https://sandbox.cashfree.com/pg"
    CASHFREE_ENV: str = "sandbox"

    RATE_LIMIT: str = "100/minute"

    @field_validator("SECRET_KEY", "JWT_SECRET_KEY")
    @classmethod
    def reject_placeholder_secrets(cls, value: str) -> str:
        placeholders = {
            "your-secret-key-here-change-in-production",
            "your-jwt-secret-key",
            "changeme",
        }
        if value.lower() in placeholders:
            raise ValueError("Replace placeholder secret values in environment configuration")
        return value

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
