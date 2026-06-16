from nats.js.api import ConsumerConfig, DeliverPolicy, AckPolicy
from app.core.observability.logging import get_logger

logger = get_logger(__name__)


class ConsumerManagerMixin:
    """
    Centralized Consumer Creation.
    Prevents spaghetti consumer configuration across the codebase.
    Requires `self.js` JetStream context.
    """

    async def create_consumer(
        self,
        stream_name: str,
        durable_name: str,
        subjects: list[str],
        max_deliver: int = 5,
        max_ack_pending: int = 1000,
        max_waiting: int = 512,
    ):
        """Builds a highly reliable, explicit-ACK consumer with retry policies and backpressure."""
        if not getattr(self, "js"):
            return None

        config = ConsumerConfig(
            durable_name=durable_name,
            filter_subjects=subjects,
            deliver_policy=DeliverPolicy.ALL,  # Enable Event Replay by default
            ack_policy=AckPolicy.EXPLICIT,  # Never use AckPolicy.NONE in production
            max_deliver=max_deliver,  # Retry attempts before Dead Letter Queue
            max_ack_pending=max_ack_pending,  # Backpressure: Maximum un-acked messages
            max_waiting=max_waiting,  # Backpressure: Maximum pending pulls
        )
        try:
            return await getattr(self, "js").add_consumer(stream_name, config)
        except Exception as e:
            logger.error(f"Failed to create consumer {durable_name}", error=str(e))
            return None
