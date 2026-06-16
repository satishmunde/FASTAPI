import hashlib
import hmac
import os
from pathlib import Path

import fakeredis
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

os.environ.setdefault("SECRET_KEY", "test-secret-key-for-pytest-suite-32chars")
os.environ.setdefault("JWT_SECRET_KEY", "test-jwt-secret-key-for-pytest-32chars")
os.environ.setdefault("DATABASE_URL", "sqlite:///./test.db")
os.environ.setdefault("CASHFREE_SECRET_KEY", "test-cashfree-secret-for-webhooks")

from app.core.setup.config import get_settings
from app.core.auth.security import create_access_token, get_password_hash

get_settings.cache_clear()

from sqlalchemy import text  # noqa: E402

from app.core.db.database import Base, SessionLocal  # noqa: E402
from app.features.users.models import Profile, User  # noqa: E402
from main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def apply_migrations():
    test_db = Path("test.db")
    if test_db.exists():
        test_db.unlink()

    alembic_cfg = Config("alembic.ini")
    alembic_cfg.set_main_option("sqlalchemy.url", os.environ["DATABASE_URL"])
    command.upgrade(alembic_cfg, "head")
    yield
    if test_db.exists():
        test_db.unlink()


@pytest.fixture(autouse=True)
def fake_redis(monkeypatch):
    client = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr("app.core.cache.cache.valkey_client", client)
    monkeypatch.setattr("app.core.cache.cache.get_valkey_client", lambda: client)
    yield client
    client.flushall()


@pytest.fixture(autouse=True)
def mock_celery_tasks(monkeypatch):
    monkeypatch.setattr(
        "app.features.auth.otp_service.send_sms_otp_task.delay",
        lambda phone, otp: None,
    )


@pytest.fixture(autouse=True)
def reset_db(db):
    yield
    for table in reversed(Base.metadata.sorted_tables):
        db.execute(text(f"DELETE FROM {table.name}"))
    db.commit()


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def regular_user(db):
    user = User(
        phone_number="+15550001111",
        password=get_password_hash("password123"),
        is_verified=True,
        is_active=True,
        is_superuser=False,
    )
    db.add(user)
    db.flush()
    db.add(Profile(user_id=user.id))
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def superuser(db):
    user = User(
        phone_number="+15550009999",
        password=get_password_hash("adminpass123"),
        is_verified=True,
        is_active=True,
        is_superuser=True,
    )
    db.add(user)
    db.flush()
    db.add(Profile(user_id=user.id))
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def auth_headers(regular_user):
    token = create_access_token(subject=regular_user.id)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def superuser_headers(superuser):
    token = create_access_token(subject=superuser.id)
    return {"Authorization": f"Bearer {token}"}


def build_cashfree_signature(payload: str, timestamp: str, secret: str) -> str:
    message = f"{timestamp}{payload}"
    return hmac.new(
        secret.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
