from typing import Callable, List, Tuple


class RegistryMixin:
    """
    Auto-registration Registry.
    Eliminates manual bootstrapping of consumers and RPCs.
    """

    def __init__(self):
        super().__init__()
        self._registered_consumers: List[Tuple[str, str, list[str], Callable]] = []
        self._registered_rpcs: List[Tuple[str, str | None, Callable]] = []
        self._middlewares: List[Callable] = []

    def consumer(self, stream_name: str, durable_name: str, subjects: list[str]) -> Callable:
        """Decorator for auto-registering JetStream consumers."""

        def decorator(func: Callable) -> Callable:
            self._registered_consumers.append((stream_name, durable_name, subjects, func))
            return func

        return decorator

    def middleware(self) -> Callable:
        """Decorator for consumer middleware (Logging, Auth, Validation)."""

        def decorator(func: Callable) -> Callable:
            self._middlewares.append(func)
            return func

        return decorator

    async def bootstrap_registry(self):
        """Called on connect() to initialize all registered endpoints."""
        if getattr(self, "nats_down", True):
            return

        # Bootstrap JetStream Consumers
        for stream, durable, subjects, func in self._registered_consumers:
            wrapped_func = self._apply_middlewares(func)
            # Create the explicit consumer definition
            await getattr(self, "create_consumer")(stream, durable, subjects)
            # Then subscribe to it
            await getattr(self, "js").subscribe(subjects[0], queue=durable, cb=wrapped_func)

    def _apply_middlewares(self, func: Callable) -> Callable:
        async def wrapper(msg):
            # Run all middlewares before executing the core function
            for mw in self._middlewares:
                await mw(msg)
            await func(msg)

        return wrapper
