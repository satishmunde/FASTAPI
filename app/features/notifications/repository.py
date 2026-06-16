from sqlalchemy.orm import Session

from app.core.db.repository import BaseRepository
from app.features.notifications.models import FCMDevice, Notification
from app.features.users.models import User


class NotificationRepository(BaseRepository[Notification]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, Notification)

    def list_for_user(self, user_id: int) -> list[Notification]:
        """List all notifications for user (backward compat)."""
        return (
            self.session.query(Notification)
            .filter(Notification.user_id == user_id)
            .order_by(Notification.created_at.desc())
            .all()
        )

    def list_for_user_paginated(
        self,
        user_id: int,
        limit: int = 20,
        offset: int = 0,
        unread_only: bool = False,
    ) -> list[Notification]:
        """List notifications with pagination and optional unread filter (G-API-02)."""
        query = (
            self.session.query(Notification)
            .filter(Notification.user_id == user_id)
            .order_by(Notification.created_at.desc())
        )
        if unread_only:
            query = query.filter(Notification.is_read.is_(False))
        return query.offset(offset).limit(limit).all()

    def mark_read(self, notification_id: int, user_id: int) -> Notification | None:
        """Mark notification as read, scoped to user (G-API-03)."""
        notification = (
            self.session.query(Notification)
            .filter(Notification.id == notification_id, Notification.user_id == user_id)
            .first()
        )
        if notification and not notification.is_read:
            notification.is_read = True
            self.session.commit()
        return notification

    def mark_all_read(self, user_id: int) -> int:
        """Mark all unread notifications as read for user."""
        result = (
            self.session.query(Notification)
            .filter(Notification.user_id == user_id, Notification.is_read.is_(False))
            .update({Notification.is_read: True}, synchronize_session=False)
        )
        self.session.commit()
        return result


class FCMDeviceRepository(BaseRepository[FCMDevice]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, FCMDevice)

    def get_active_for_user(self, user_id: int) -> FCMDevice | None:
        return (
            self.session.query(FCMDevice)
            .filter(FCMDevice.user_id == user_id, FCMDevice.active.is_(True))
            .first()
        )


class UserLookupRepository(BaseRepository[User]):
    """Read-only user lookups for notification targeting."""

    def __init__(self, session: Session) -> None:
        super().__init__(session, User)

    def get_by_id(self, user_id: int) -> User | None:
        return super().get_by_id(user_id)

    def get_by_phone(self, phone_number: str) -> User | None:
        return self.get_by_field("phone_number", phone_number)

    def get_active_users(self) -> list[User]:
        return self.session.query(User).filter(User.is_active.is_(True)).all()
