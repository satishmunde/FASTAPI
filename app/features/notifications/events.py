import os

import firebase_admin
from firebase_admin import credentials, messaging

import json
from app.core.setup.container import container
from app.core.setup.config import settings
from app.core.db.database import get_db_session
from app.core.observability.logging import get_logger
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


async def handle_fcm_event(msg):
    """NATS JetStream consumer for FCM push notifications."""
    try:
        data = json.loads(msg.data.decode())
        registration_id = data.get("registration_id")
        title = data.get("title")
        body = data.get("body")
        payload = data.get("data")
        
        # Run original logic
        _process_fcm(registration_id, title, body, payload)
        await msg.ack()
    except Exception as e:
        logger.error("Failed processing FCM event", error=str(e))
        await msg.nak(delay=5.0)

def _process_fcm(registration_id: str, title: str, body: str, data: dict | None = None) -> bool:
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
        with get_db_session() as db:
            device = db.query(FCMDevice).filter(FCMDevice.registration_id == registration_id).first()
            if device:
                device.active = False
                db.commit()
        return False

async def start_notification_consumers():
    """Register NATS consumers for Notifications."""
    if not container.nats.is_connected():
        return
        
    try:
        await container.nats.js.add_stream(name="NOTIFICATIONS", subjects=["notifications.*"]) # type: ignore
    except Exception:
        pass
        
    await container.nats.push_subscribe(
        subject="notifications.fcm.send",
        queue_group="notification_workers",
        callback=handle_fcm_event
    )
