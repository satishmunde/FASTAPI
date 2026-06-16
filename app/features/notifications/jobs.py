from datetime import datetime, timedelta, timezone

from app.core.jobs.celery_app import celery_app
from app.core.db.database import get_db_session
from app.features.notifications.models import FCMDevice

@celery_app.task(name="app.features.notifications.jobs.cleanup_inactive_fcm_devices")
def cleanup_inactive_fcm_devices() -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(days=30)
    with get_db_session() as db:
        devices = (
            db.query(FCMDevice)
            .filter(FCMDevice.active.is_(True), FCMDevice.last_used < cutoff)
            .all()
        )
        for device in devices:
            device.active = False
        db.commit()
        return len(devices)
