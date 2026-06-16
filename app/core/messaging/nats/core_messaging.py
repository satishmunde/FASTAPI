import time
from typing import Callable, Any
from app.core.observability.logging import get_logger

logger = get_logger(__name__)


class CoreMessagingMixin:
    """
    Core Pub/Sub, Request/Reply, and Queue Groups.
    Powered by Prometheus Metrics.
    """

    def _prepare_payload(self, message: Any) -> bytes:
        return message if isinstance(message, bytes) else getattr(self, "serialize")(message)

    def _wrap_metrics_callback(self, callback: Callable) -> Callable:
        async def _metrics_wrapper(msg):
            getattr(self, "track_consume")(msg.subject)
            await callback(msg)

        return _metrics_wrapper

    async def publish(self, subject: str, message: Any, headers: dict | None = None):
        """Fire-and-Forget Pub/Sub."""
        if getattr(self, "nats_down", True):
            return

        start_time = time.perf_counter()
        payload = self._prepare_payload(message)

        await getattr(self, "nc").publish(subject, payload, headers=headers)

        getattr(self, "track_publish")(subject, time.perf_counter() - start_time)

    async def request(self, subject: str, message: Any, timeout: float = 2.0) -> bytes | None:
        """RPC Request-Reply Pattern."""
        if getattr(self, "nats_down", True):
            return None

        payload = self._prepare_payload(message)
        try:
            start_time = time.perf_counter()
            msg = await getattr(self, "nc").request(subject, payload, timeout=timeout)
            getattr(self, "track_rpc_latency")(subject, time.perf_counter() - start_time)
            return msg.data  # type: ignore
        except Exception:
            getattr(self, "track_rpc_failure")(subject)
            return None

    async def subscribe(self, subject: str, callback: Callable):
        """Wildcard Subscription with Metrics Injection."""
        if getattr(self, "nats_down", True):
            return None

        return await getattr(self, "nc").subscribe(
            subject, cb=self._wrap_metrics_callback(callback)
        )

    async def subscribe_queue(self, subject: str, queue_group: str, callback: Callable):
        """Queue Groups for Load Balancing."""
        if getattr(self, "nats_down", True):
            return None

        return await getattr(self, "nc").subscribe(
            subject, queue=queue_group, cb=self._wrap_metrics_callback(callback)
        )

    def rpc(self, subject: str, queue_group: str | None = None) -> Callable:
        """
        Clean Decorator for RPC Request/Reply.
        Usage:
            @nats_service.rpc("user.get")
            async def get_user(msg): ...
        """

        def decorator(func: Callable) -> Callable:
            # We don't await here since decorators run at import time.
            # The actual subscription must be bootstrapped during startup.
            # We store the mapping in the service.
            if not hasattr(self, "_rpc_handlers"):
                self._rpc_handlers: list[tuple[str, str | None, Callable]] = []
            self._rpc_handlers.append((subject, queue_group, func))
            return func

        return decorator

    async def bootstrap_rpc(self):
        """Must be called after connect() to register all @rpc endpoints."""
        if not hasattr(self, "_rpc_handlers") or getattr(self, "nats_down", True):
            return

        for subject, queue_group, func in self._rpc_handlers:
            if queue_group:
                await self.subscribe_queue(subject, queue_group, func)
            else:
                await self.subscribe(subject, func)
