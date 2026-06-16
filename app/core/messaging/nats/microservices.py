from typing import Callable
import nats.micro  # type: ignore

from app.core.observability.logging import get_logger

logger = get_logger(__name__)


class MicroservicesMixin:
    """
    NATS Microservices Framework handling Service Discovery,
    Built-in RPC, and Health Checks.
    """

    async def add_service(
        self, name: str, version: str, description: str, endpoint_name: str, callback: Callable
    ):
        """Service Discovery & Built-in RPC."""
        if getattr(self, "nats_down", True):
            return None
        try:
            # Registers the service to the cluster, enabling Prometheus metrics natively
            svc = await nats.micro.add_service(
                getattr(self, "nc"),
                name=name,
                version=version,
                description=description,
            )

            # Add an endpoint for Request/Reply RPC
            await svc.add_endpoint(name=endpoint_name, handler=callback)
            logger.info(f"Microservice registered: {name} v{version}")
            return svc
        except Exception as e:
            logger.error(f"Failed to register microservice: {e}")
            return None
