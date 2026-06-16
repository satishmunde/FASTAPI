from app.core.messaging.nats.service import NatsService
from app.core.messaging.ws.manager import ConnectionManager

nats_service = NatsService()
ws_manager = ConnectionManager(nats_client=nats_service)

__all__ = ["nats_service", "ws_manager"]
