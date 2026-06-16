from typing import Any
from app.core.messaging.nats.constants import Headers


class SchedulerMixin:
    """
    JetStream Delayed Delivery Engine.
    Schedules future events without needing Celery or external cron jobs.
    Requires `JetStreamMixin.js_publish` availability.
    """

    async def schedule(self, subject: str, message: Any, delay_sec: int, msg_id: str | None = None):
        """
        Schedules a message for delivery in the future.
        Use Cases: OTP Expiry, Reminders, Retries.
        """
        if getattr(self, "nats_down", True):
            return

        headers = {Headers.DELAY: str(delay_sec)}
        if msg_id:
            headers[Headers.EVENT_ID] = msg_id

        return await getattr(self, "js_publish")(
            subject, message, msg_id=msg_id, delay_sec=delay_sec
        )
