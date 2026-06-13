import os
from datetime import datetime, timedelta, timezone

import firebase_admin
from firebase_admin import credentials, messaging

from app.core.celery_app import celery_app
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.logging import get_logger
from app.features.notifications.models import FCMDevice

logger = get_logger(__name__)
firebase_initialized = False


def initialize_firebase() -> bool:
    global firebase_initialized
    if firebase_initialized:
        return True
    cred_file = settings.FIREBASE_SERVICE_ACCOUNT_FILE
    if not cred_file or not os.path.exists(cred_file):
        return False
    try:
        cred = credentials.Certificate(cred_file)
        firebase_admin.initialize_app(cred)
        firebase_initialized = True
        return True
    except Exception:
        logger.exception("Firebase initialization failed")
        return False


@celery_app.task(name="app.features.notifications.tasks.send_fcm_notification_task")
def send_fcm_notification_task(registration_id: str, title: str, body: str, data: dict | None = None) -> bool:
    if not initialize_firebase():
        logger.warning("FCM skipped; Firebase not initialized")
        return True

    stringified_data = {str(k): str(v) for k, v in (data or {}).items()}
    message = messaging.Message(
        notification=messaging.Notification(title=title, body=body),
        data=stringified_data,
        token=registration_id,
    )
    try:
        messaging.send(message)
        return True
    except messaging.UnregisteredError:
        db = SessionLocal()
        try:
            device = db.query(FCMDevice).filter(FCMDevice.registration_id == registration_id).first()
            if device:
                device.active = False
                db.commit()
        finally:
            db.close()
        return False


@celery_app.task(name="app.features.notifications.tasks.cleanup_inactive_fcm_devices")
def cleanup_inactive_fcm_devices() -> int:
    db = SessionLocal()
    cutoff = datetime.now(timezone.utc) - timedelta(days=30)
    try:
        devices = (
            db.query(FCMDevice)
            .filter(FCMDevice.active.is_(True), FCMDevice.last_used < cutoff)
            .all()
        )
        for device in devices:
            device.active = False
        db.commit()
        return len(devices)
    finally:
        db.close()
