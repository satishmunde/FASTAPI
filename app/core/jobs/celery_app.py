from celery import Celery
from celery.schedules import crontab

from app.core.setup.config import settings

celery_app = Celery(
    "app_tasks",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.VALKEY_URL,
)

celery_app.conf.update(
    task_track_started=True,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    
    # Advanced Enterprise Reliability Features
    task_acks_late=True,                     # Only acknowledge after task finishes successfully
    task_reject_on_worker_lost=True,         # Requeue task if worker crashes
    worker_prefetch_multiplier=1,            # Fair dispatching (don't hoard tasks)
    
    # Resource Limits & Timeouts
    task_time_limit=1800,                    # Hard kill after 30 minutes
    task_soft_time_limit=1500,               # Raise SoftTimeLimitExceeded after 25 minutes
    
    # Connection Pooling
    broker_pool_limit=10,                    # Maximum number of connections to the broker
    broker_connection_retry_on_startup=True,
    
    # Beat schedule for periodic tasks (G-RUN-03)
    beat_schedule={
        "cleanup-inactive-fcm-devices": {
            "task": "app.features.notifications.jobs.cleanup_inactive_fcm_devices",
            "schedule": crontab(hour=2, minute=0),  # Daily at 2 AM
        },
    },
)

celery_app.autodiscover_tasks(
    [
        "app.features.notifications.jobs",
        "app.features.auth.events",
        "app.features.notifications.events",
    ],
    force=True,
)
