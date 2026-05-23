import os
from typing import List, Union
from pydantic import AnyHttpUrl, BeforeValidator
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing_extensions import Annotated


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_ignore_empty=True, extra="ignore"
    )

    DEBUG: bool = True
    SECRET_KEY: str = "your-secret-key-here-change-in-production"
    PROJECT_NAME: str = "Template Core Services"
    ALLOWED_HOSTS: str = "localhost,127.0.0.1,0.0.0.0"

    # Database Configuration
    DATABASE_URL: str = "sqlite:///./sql_app.db"

    # Redis Configuration
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"

    # Email Configuration
    EMAIL_HOST: str = "smtp.gmail.com"
    EMAIL_PORT: int = 587
    EMAIL_USE_TLS: bool = True
    EMAIL_HOST_USER: str = "your-email@gmail.com"
    EMAIL_HOST_PASSWORD: str = "your-app-password"
    DEFAULT_FROM_EMAIL: str = "your-email@gmail.com"

    # SMS Configuration (Fast2SMS)
    FAST2SMS_API_KEY: str = ""
    FAST2SMS_SENDER_ID: str = "SENDER"

    # Firebase Configuration
    FIREBASE_SERVICE_ACCOUNT_FILE: str = ""
    FIREBASE_PROJECT_ID: str = ""

    # JWT Configuration
    JWT_SECRET_KEY: str = "your-jwt-secret-key"
    JWT_ACCESS_TOKEN_LIFETIME: int = 5  # in minutes
    JWT_REFRESH_TOKEN_LIFETIME: int = 1440  # in minutes (24 hours)

    # Company Information
    COMPANY_NAME: str = "TemplateCore"
    COMPANY_EMAIL: str = "support@example.com"
    COMPANY_PHONE: str = ""
    COMPANY_WEBSITE: str = "https://example.com"

    # Payment Gateway Configuration (Cashfree)
    CASHFREE_APP_ID: str = ""
    CASHFREE_SECRET_KEY: str = ""
    CASHFREE_API_URL: str = "https://sandbox.cashfree.com/pg"
    CASHFREE_ENV: str = "sandbox"


settings = Settings()
