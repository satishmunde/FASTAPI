from app.core.messaging.nats.schemas.base import BaseEvent


class OrderProcessedEvent(BaseEvent):
    """Event emitted when an order completes processing."""

    order_id: int
    status: str
