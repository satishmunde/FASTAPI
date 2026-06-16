from datetime import datetime, timezone

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.db.database import get_db
from app.core.observability.logging import get_logger
from app.core.web.schemas import DispatchResponse
from app.core.messaging import ws_manager
from app.features.notifications.models import FCMDevice, Notification
from app.features.notifications.repository import FCMDeviceRepository, NotificationRepository, UserLookupRepository
from app.features.notifications.schemas import NotificationCreate, NotificationResponse
import json
from app.core.setup.container import container

logger = get_logger(__name__)


class FCMService:
    def register_device(
        self,
        db: Session,
        user_id: int,
        registration_id: str,
        device_type: str = "android",
        device_id: str | None = None,
        device_name: str | None = None,
    ) -> tuple[FCMDevice, bool, int]:
        repo = FCMDeviceRepository(db)
        existing_device = repo.get_by_field("registration_id", registration_id)
        deactivated_count = 0

        active_devices = (
            db.query(FCMDevice)
            .filter(
                FCMDevice.user_id == user_id,
                FCMDevice.active.is_(True),
                FCMDevice.registration_id != registration_id,
            )
            .all()
        )
        for dev in active_devices:
            dev.active = False
            deactivated_count += 1

        if existing_device:
            existing_device.user_id = user_id
            existing_device.active = True
            existing_device.device_id = device_id or existing_device.device_id
            existing_device.device_name = device_name or existing_device.device_name
            existing_device.type = device_type
            existing_device.last_used = datetime.now(timezone.utc)
            device = existing_device
            created = False
        else:
            device = FCMDevice(
                user_id=user_id,
                registration_id=registration_id,
                device_id=device_id,
                device_name=device_name,
                type=device_type,
                active=True,
                last_used=datetime.now(timezone.utc),
            )
            repo.add(device)
            created = True

        repo.commit()
        repo.refresh(device)
        return device, created, deactivated_count

    def send_push_notification(
        self,
        device: FCMDevice,
        title: str,
        message: str,
        data: dict | None = None,
    ) -> None:
        if device and device.active:
            import asyncio
            payload = json.dumps({
                "registration_id": device.registration_id,
                "title": title,
                "body": message,
                "data": data
            }).encode()
            try:
                loop = asyncio.get_running_loop()
                loop.create_task(container.nats.js_publish("notifications.fcm.send", payload))
            except RuntimeError:
                pass


class NotificationDispatchService:
    def __init__(self, db: Session) -> None:
        self.notifications = NotificationRepository(db)
        self.devices = FCMDeviceRepository(db)
        self.users = UserLookupRepository(db)
        self.fcm = FCMService()

    def list_for_user(self, user_id: int) -> list[NotificationResponse]:
        items = self.notifications.list_for_user(user_id)
        return [NotificationResponse.from_notification(item) for item in items]

    def _resolve_targets(self, payload: NotificationCreate) -> list:
        if payload.user_id:
            user = self.users.get_by_id(payload.user_id)
            return [user] if user else []
        if payload.phone_number:
            user = self.users.get_by_phone(payload.phone_number)
            return [user] if user else []
        return self.users.get_active_users()

    @staticmethod
    def _to_ws_payload(notification: Notification) -> dict:
        return {
            "event": "notification",
            "data": {
                "id": notification.id,
                "title": notification.title,
                "message": notification.message,
                "notification_type": notification.notification_type,
                "image_url": notification.image_url,
                "metadata": notification.get_metadata(),
                "created_at": notification.created_at.isoformat(),
            },
        }

    def dispatch_sync(self, payload: NotificationCreate) -> DispatchResponse:
        """Synchronous dispatch for broadcast notifications (G-STYLE-01)."""
        from fastapi import HTTPException

        targets = self._resolve_targets(payload)
        if not targets:
            raise HTTPException(status_code=404, detail="No target users found")

        # Limit broadcast to prevent abuse (G-SEC-04)
        max_broadcast = 100
        if len(targets) > max_broadcast:
            raise HTTPException(status_code=400, detail=f"Broadcast limited to {max_broadcast} users")

        created_ids: list[int] = []
        for target in targets:
            notification = Notification(
                user_id=target.id,
                title=payload.title,
                message=payload.message,
                notification_type=payload.notification_type,
                image_url=payload.image_url,
            )
            notification.set_metadata(payload.metadata)
            self.notifications.add(notification)
            self.notifications.flush()

            # Fire-and-forget WS message (sync wrapper for async)
            import asyncio
            try:
                asyncio.get_running_loop().create_task(
                    ws_manager.send_personal_message(self._to_ws_payload(notification), str(target.id))
                )
            except RuntimeError:
                # No event loop in thread
                pass

            device = self.devices.get_active_for_user(target.id)
            if device:
                self.fcm.send_push_notification(
                    device=device,
                    title=notification.title,
                    message=notification.message,
                    data=notification.get_metadata(),
                )
            created_ids.append(notification.id)

        self.notifications.commit()
        logger.info("Notifications dispatched", count=len(created_ids))
        return DispatchResponse(message="Notification dispatched", ids=created_ids)


fcm_service = FCMService()


def get_notification_dispatch_service(db: Session = Depends(get_db)) -> NotificationDispatchService:
    return NotificationDispatchService(db)
