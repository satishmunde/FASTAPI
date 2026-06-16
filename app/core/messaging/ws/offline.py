from typing import List
import msgspec
from app.core.cache.service import cache_service
from app.core.messaging.ws.schemas import WsMessage

class OfflineQueueManager:
    """
    Valkey-backed Offline Message Queue.
    Stores messages for offline users to replay when they reconnect.
    """
    PREFIX = "ws:offline:"

    async def push_offline(self, user_id: str, message: WsMessage, max_queue: int = 100):
        """Pushes a message to the offline queue and trims old messages."""
        key = f"{self.PREFIX}{user_id}"
        raw_msg = msgspec.json.encode(message)
        # Push to right (end) of list
        await cache_service.client_write.rpush(key, raw_msg) # type: ignore
        # Keep only the last `max_queue` messages
        await cache_service.client_write.ltrim(key, -max_queue, -1) # type: ignore
        # Expire offline messages after 7 days
        await cache_service.client_write.expire(key, 7 * 24 * 3600)

    async def replay_and_clear(self, user_id: str) -> List[WsMessage]:
        """Fetches all offline messages and clears the queue."""
        key = f"{self.PREFIX}{user_id}"
        # LRange is inclusive
        raw_msgs = await cache_service.client_read.lrange(key, 0, -1) # type: ignore
        if not raw_msgs:
            return []
            
        await cache_service.client_write.delete(key)
        
        decoder = msgspec.json.Decoder(WsMessage)
        messages = []
        for raw in raw_msgs:
            try:
                messages.append(decoder.decode(raw))
            except Exception:
                pass
        return messages

offline_queue = OfflineQueueManager()
