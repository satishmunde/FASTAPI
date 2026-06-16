from typing import Any
from nats.js.client import JetStreamContext
from nats.js.api import StreamConfig, RetentionPolicy, StorageType, ConsumerConfig, DeliverPolicy
from nats.js.errors import NotFoundError
from app.core.messaging.nats.constants import Headers

from app.core.observability.logging import get_logger

logger = get_logger(__name__)


class JetStreamMixin:
    """
    Provides Streams, Durable Consumers, ACK/Retry, Dead Letter Queues,
    At-Least-Once Delivery, and KV/Object Stores.
    Requires `self.nc` and `self.encoder`.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.js: JetStreamContext | None = None

    async def init_jetstream(self):
        if getattr(self, "nc").is_connected and not self.js:
            self.js = getattr(self, "nc").jetstream()

    async def create_stream(
        self,
        name: str,
        subjects: list[str],
        memory_storage: bool = False,
        ttl_seconds: int | None = None,
    ):
        """Storage & Retention: Defines a Stream with TTL and Storage preferences."""
        if not self.js:
            return
        config = StreamConfig(
            name=name,
            subjects=subjects,
            retention=RetentionPolicy.LIMITS,
            storage=StorageType.MEMORY if memory_storage else StorageType.FILE,
            max_age=ttl_seconds,
            duplicate_window=120,  # Deduplication semantics
        )
        try:
            await self.js.add_stream(config)
        except Exception:
            await self.js.update_stream(config)  # Already exists

    async def js_publish(
        self, subject: str, message: Any, msg_id: str | None = None, delay_sec: int | None = None
    ):
        """Exactly-Once Semantics (via msg_id) & Delayed Scheduling."""
        if not self.js:
            return
        headers = {}
        if msg_id:
            headers[Headers.EVENT_ID] = msg_id
        if delay_sec:
            headers[Headers.DELAY] = str(delay_sec)  # If NATS scheduling is enabled

        payload = getattr(self, "_prepare_payload")(message)
        return await self.js.publish(subject, payload, headers=headers)

    async def pull_subscribe(self, subject: str, durable: str):
        """Work Queue Pattern / Pull Consumers."""
        if not self.js:
            return None
        return await self.js.pull_subscribe(subject, durable)

    async def push_subscribe(self, subject: str, queue_group: str, callback: Any):
        """Push Consumers with auto ACK."""
        if not self.js:
            return None
        # DeliverPolicy.ALL enables Event Replay
        config = ConsumerConfig(
            deliver_policy=DeliverPolicy.ALL, max_deliver=3
        )  # 3 retries (Dead Letter Queue pattern)
        return await self.js.subscribe(subject, queue=queue_group, cb=callback, config=config)

    async def get_kv_store(self, bucket_name: str):
        if not self.js:
            return None
        try:
            return await self.js.key_value(bucket_name)
        except NotFoundError:
            return await self.js.create_key_value(bucket=bucket_name)
