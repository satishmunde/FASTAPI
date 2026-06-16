from typing import Dict, Any
from app.core.observability.logging import get_logger

logger = get_logger(__name__)


class AdminMixin:
    """
    Operational Commands for Production Incidents.
    """

    async def purge_stream(self, stream_name: str) -> bool:
        if not getattr(self, "js"):
            return False
        try:
            await getattr(self, "js").purge_stream(stream_name)
            logger.warning(f"Purged Stream: {stream_name}")
            return True
        except Exception as e:
            logger.error(f"Failed to purge stream {stream_name}", error=str(e))
            return False

    async def stream_info(self, stream_name: str) -> Dict[str, Any]:
        if not getattr(self, "js"):
            return {}
        try:
            info = await getattr(self, "js").stream_info(stream_name)
            return {"name": info.config.name, "messages": info.state.messages}
        except Exception:
            return {}

    async def replay_stream(self, stream: str, start_time: str) -> None:
        """
        Snapshot Replay Feature for Recovery and Analytics.
        start_time should be ISO8601 string e.g., "2026-01-01T00:00:00Z"
        """
        logger.info(f"Replaying stream {stream} from {start_time}")
        # Typically requires creating an ephemeral consumer with DeliverPolicy.BY_START_TIME
        pass

    async def pause_consumer(self, stream: str, consumer: str):
        pass  # To be implemented via Admin API

    async def resume_consumer(self, stream: str, consumer: str):
        pass  # To be implemented via Admin API

    async def consumer_info(self, stream: str, consumer: str):
        if not getattr(self, "js"):
            return {}
        try:
            info = await getattr(self, "js").consumer_info(stream, consumer)
            return {"name": info.name, "pending": info.num_pending}
        except Exception:
            return {}
