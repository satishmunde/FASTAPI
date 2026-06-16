from app.core.messaging.nats.constants import Streams, Subjects
from nats.js.api import RetentionPolicy, StorageType, StreamConfig
from app.core.observability.logging import get_logger

logger = get_logger(__name__)


class StreamManagerMixin:
    """
    Auto-creates streams on startup.
    Ensures that stream topologies (Replicas, Retention, TTL) are centrally defined.
    Requires `self.js` JetStream context.
    """

    async def bootstrap_streams(self):
        """Run on startup to verify/create all system streams."""
        if not getattr(self, "js"):
            return

        # 1. ORDERS (WorkQueue Retention, 30 Days)
        await self._upsert_stream(
            name=Streams.ORDERS_STREAM,
            subjects=[Subjects.ORDERS_ALL],
            retention=RetentionPolicy.WORK_QUEUE,
            replicas=3,
            max_age=30 * 24 * 60 * 60,
        )

        # 2. EMAIL (WorkQueue Retention)
        await self._upsert_stream(
            name=Streams.EMAIL,
            subjects=[Subjects.EMAIL_SEND],
            retention=RetentionPolicy.WORK_QUEUE,
            replicas=3,
        )

        # 3. AUDIT (Limits Retention with 90 Days TTL)
        await self._upsert_stream(
            name=Streams.AUDIT,
            subjects=[Subjects.AUDIT_EVENT],
            retention=RetentionPolicy.LIMITS,
            replicas=3,
            max_age=90 * 24 * 60 * 60,
        )

        # 4. ANALYTICS (Interest Retention)
        await self._upsert_stream(
            name=Streams.ANALYTICS,
            subjects=[Subjects.ANALYTICS_EVENT],
            retention=RetentionPolicy.INTEREST,
            replicas=1,
        )

        logger.info("NATS Streams bootstrapped successfully.")

    async def _upsert_stream(
        self,
        name: str,
        subjects: list[str],
        retention: RetentionPolicy,
        replicas: int = 1,
        max_age: int | None = None,
    ):
        config = StreamConfig(
            name=name,
            subjects=subjects,
            retention=retention,
            storage=StorageType.FILE,
            num_replicas=replicas,
            max_age=max_age,
            duplicate_window=120,  # Deduplication window
        )
        try:
            await getattr(self, "js").add_stream(config)
        except Exception:
            await getattr(self, "js").update_stream(config)
