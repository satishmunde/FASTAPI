from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery(
    "app_tasks",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.REDIS_URL,
)

celery_app.conf.update(
    task_track_started=True,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    # Beat schedule for periodic tasks (G-RUN-03)
    beat_schedule={
        "cleanup-inactive-fcm-devices": {
            "task": "app.features.notifications.tasks.cleanup_inactive_fcm_devices",
            "schedule": crontab(hour=2, minute=0),  # Daily at 2 AM
        },
    },
)

celery_app.autodiscover_tasks(
    [
        "app.features.auth.tasks",
        "app.features.notifications.tasks",
    ],
    force=True,
)
