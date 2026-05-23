from celery import Celery
from app.core.config import settings

# Create Celery instance
celery_app = Celery(
    "app_tasks",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.REDIS_URL
)

# Configure Celery serialization and timeouts
celery_app.conf.update(
    task_track_started=True,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
)

# Auto-discover task lists under our tasks package
celery_app.autodiscover_tasks([
    "app.tasks.sms",
    "app.tasks.email",
    "app.tasks.notifications"
], force=True)
