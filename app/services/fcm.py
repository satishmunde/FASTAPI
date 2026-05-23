import logging
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app.models.notification import FCMDevice
from app.tasks.notifications import send_fcm_notification_task

logger = logging.getLogger(__name__)


class FCMService:
    def register_device(
        self,
        db: Session,
        user_id: int,
        registration_id: str,
        device_type: str = "android",
        device_id: str = None,
        device_name: str = None
    ) -> tuple[FCMDevice, bool, int]:
        """
        Register a device token with single active device constraint per user
        
        Returns:
            device: FCMDevice instance
            created: Boolean indicating if it's a new database record
            deactivated_count: Count of other user devices deactivated during registration
        """
        logger.info(f"Registering FCM token for user_id: {user_id}")
        
        try:
            # Check if this exact token is already registered (even for another user)
            existing_device = db.query(FCMDevice).filter(FCMDevice.registration_id == registration_id).first()
            deactivated_count = 0
            created = False
            
            # 1. Deactivate other active devices for this specific user
            active_devices = db.query(FCMDevice).filter(
                FCMDevice.user_id == user_id,
                FCMDevice.active == True,
                FCMDevice.registration_id != registration_id
            ).all()
            
            for dev in active_devices:
                dev.active = False
                deactivated_count += 1
                
            if existing_device:
                # Update existing device record
                existing_device.user_id = user_id
                existing_device.active = True
                existing_device.device_id = device_id or existing_device.device_id
                existing_device.device_name = device_name or existing_device.device_name
                existing_device.type = device_type
                existing_device.last_used = datetime.now(timezone.utc)
                device = existing_device
            else:
                # Create fresh record
                device = FCMDevice(
                    user_id=user_id,
                    registration_id=registration_id,
                    device_id=device_id,
                    device_name=device_name,
                    type=device_type,
                    active=True,
                    last_used=datetime.now(timezone.utc)
                )
                db.add(device)
                created = True
                
            db.commit()
            db.refresh(device)
            logger.info(f"FCM token registered. Created: {created}. Deactivated count: {deactivated_count}")
            return device, created, deactivated_count
        except Exception as e:
            db.rollback()
            logger.error(f"FCM device registration transaction failed: {str(e)}")
            raise

    def send_push_notification(self, device: FCMDevice, title: str, message: str, data: dict = None):
        """Enqueue FCM push sending via Celery task"""
        if device and device.active:
            send_fcm_notification_task.delay(device.registration_id, title, message, data)


fcm_service = FCMService()
