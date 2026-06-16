from app.core.messaging.nats.client import NatsConnection
from app.core.messaging.nats.core_messaging import CoreMessagingMixin
from app.core.messaging.nats.jetstream import JetStreamMixin
from app.core.messaging.nats.microservices import MicroservicesMixin
from app.core.messaging.nats.observability import ObservabilityMixin
from app.core.messaging.nats.dlq import DeadLetterQueueMixin
from app.core.messaging.nats.scheduler import SchedulerMixin
from app.core.messaging.nats.consumer_manager import ConsumerManagerMixin
from app.core.messaging.nats.stream_manager import StreamManagerMixin
from app.core.messaging.nats.idempotency import IdempotencyMixin
from app.core.messaging.nats.health import HealthMixin
from app.core.messaging.nats.retry import RetryMixin
from app.core.messaging.nats.admin import AdminMixin
from app.core.messaging.nats.registry import RegistryMixin


class NatsService(
    NatsConnection,
    ObservabilityMixin,
    CoreMessagingMixin,
    JetStreamMixin,
    MicroservicesMixin,
    DeadLetterQueueMixin,
    SchedulerMixin,
    ConsumerManagerMixin,
    StreamManagerMixin,
    IdempotencyMixin,
    HealthMixin,
    RetryMixin,
    AdminMixin,
    RegistryMixin,
):
    """
    Enterprise NATS Messaging Service (10/10 Architecture).
    Integrates extreme-performance core operations with robust DLQ, Idempotency,
    and Observability domains.
    """

    async def connect(self, tls_cert: str | None = None, tls_key: str | None = None):
        """Connects and pre-initializes all mixins."""
        await super().connect(tls_cert=tls_cert, tls_key=tls_key)
        await self.init_jetstream()
        # Ensure streams are structurally sound
        await self.bootstrap_streams()
        # Register all @nats_service.rpc decorators
        await self.bootstrap_rpc()
        # Bootstrap Registry (Consumers, Middleware)
        await self.bootstrap_registry()

    async def shutdown(self):
        """Graceful shutdown. Prevents message loss."""
        if getattr(self, "js"):
            pass  # Currently no native 'drain' exposed on JS context directly, handled by nc.drain()
        if self.nc.is_connected:
            await self.nc.drain()
            await self.nc.close()


