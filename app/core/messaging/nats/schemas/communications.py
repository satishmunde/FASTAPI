from app.core.messaging.nats.schemas.base import BaseEvent


class NotificationCreatedEvent(BaseEvent):
    """Event emitted when a user notification is created."""

    user_id: int
    title: str
    body: str


class EmailSendEvent(BaseEvent):
    """Command event to dispatch an email via a worker."""

    to_email: str
    subject: str
    body: str
