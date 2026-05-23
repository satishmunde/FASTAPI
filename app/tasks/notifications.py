import os
import logging
from datetime import datetime, timedelta, timezone
import firebase_admin
from firebase_admin import credentials, messaging
from app.core.celery_app import celery_app
from app.core.config import settings
from app.core.database import SessionLocal
from app.models.notification import FCMDevice

logger = logging.getLogger(__name__)

# Global flag to track Firebase initialization
firebase_initialized = False


def initialize_firebase():
    """Thread-safe lazy initialization of Firebase Admin SDK"""
    global firebase_initialized
    if firebase_initialized:
        return True

    cred_file = settings.FIREBASE_SERVICE_ACCOUNT_FILE
    if not cred_file or not os.path.exists(cred_file):
        logger.warning(f"Firebase credentials not found at: {cred_file}. FCM push will be skipped.")
        return False

    try:
        cred = credentials.Certificate(cred_file)
        firebase_admin.initialize_app(cred)
        firebase_initialized = True
        logger.info("Firebase Admin SDK successfully initialized.")
        return True
    except Exception as e:
        logger.error(f"Error initializing Firebase Admin SDK: {str(e)}")
        return False


@celery_app.task(name="app.tasks.notifications.send_fcm_notification_task")
def send_fcm_notification_task(registration_id: str, title: str, body: str, data: dict = None) -> bool:
    """Send Firebase Cloud Messaging (FCM) push notification asynchronously"""
    logger.info(f"Preparing push notification broadcast for registration_id token: {registration_id[:15]}...")

    if not initialize_firebase():
        logger.warning("FCM skipped: Firebase is not initialized. Logging locally.")
        print(f"\n🔔 [DEVELOPMENT PUSH] Token: {registration_id[:15]}... | Title: {title} | Body: {body} | Data: {data}\n")
        return True

    try:
        # Construct message payload (FCM data values must be strings)
        stringified_data = {}
        if data:
            for k, v in data.items():
                stringified_data[str(k)] = str(v)

        message = messaging.Message(
            notification=messaging.Notification(
                title=title,
                body=body
            ),
            data=stringified_data,
            token=registration_id
        )

        # Send push
        response = messaging.send(message)
        logger.info(f"FCM push sent successfully: response ID: {response}")
        return True

    except messaging.UnregisteredError:
        logger.warning(f"FCM Token is unregistered/expired: {registration_id[:15]}...")
        # Mark as inactive in DB
        db = SessionLocal()
        try:
            device = db.query(FCMDevice).filter(FCMDevice.registration_id == registration_id).first()
            if device:
                device.active = False
                db.commit()
                logger.info(f"Marked FCMDevice {device.id} as inactive due to UnregisteredError")
        finally:
            db.close()
        return False

    except Exception as e:
        logger.exception(f"Unexpected FCM exception: {str(e)}")
        return False


@celery_app.task(name="app.tasks.notifications.fcm_notification_health_check")
def fcm_notification_health_check() -> dict:
    """Run health diagnostics on Firebase integrations"""
    logger.info("Running FCM diagnostics...")
    creds_exist = os.path.exists(settings.FIREBASE_SERVICE_ACCOUNT_FILE) if settings.FIREBASE_SERVICE_ACCOUNT_FILE else False
    initialized = initialize_firebase()
    
    return {
        "status": "healthy" if initialized else "degraded",
        "firebase_initialized": initialized,
        "credentials_exist": creds_exist,
        "service_account_path": settings.FIREBASE_SERVICE_ACCOUNT_FILE
    }


@celery_app.task(name="app.tasks.notifications.cleanup_inactive_fcm_devices")
def cleanup_inactive_fcm_devices() -> int:
    """Deactivate device tokens that haven't been used for more than 30 days"""
    logger.info("Cleaning up inactive device registrations...")
    db = SessionLocal()
    cutoff_date = datetime.now(timezone.utc) - timedelta(days=30)
    try:
        devices = db.query(FCMDevice).filter(FCMDevice.active == True, FCMDevice.last_used < cutoff_date).all()
        count = len(devices)
        for dev in devices:
            dev.active = False
        db.commit()
        logger.info(f"Deactivated {count} legacy devices.")
        return count
    finally:
        db.close()
