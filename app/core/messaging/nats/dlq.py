from typing import Any
from app.core.observability.logging import get_logger

logger = get_logger(__name__)


class DeadLetterQueueMixin:
    """
    Dead Letter Queue (DLQ) Recovery Engine.
    Routes permanently failed messages to isolated investigation queues.
    Requires `CoreMessagingMixin.publish` availability.
    """

    async def route_to_dlq(
        self, dlq_subject: str, original_subject: str, failed_payload: Any, error_msg: str
    ):
        """Moves a poisoned message to the Dead Letter Queue."""
        if getattr(self, "nats_down", True):
            return

        logger.error(f"Routing to DLQ [{dlq_subject}] from [{original_subject}]", error=error_msg)

        # We append failure metadata to the raw bytes or dict
        dlq_wrapper = {
            "failed_subject": original_subject,
            "error": error_msg,
            "original_payload": failed_payload,
        }

        # Leverage the native publisher
        await getattr(self, "publish")(dlq_subject, dlq_wrapper)
