import time
import json
from typing import List, Dict, Any
from app.core.cache.service import cache_service

from app.core.messaging.ws.constants import WSSubjects

class PresenceManager:
    """
    Valkey-backed Presence Tracking with Metadata.
    Tracks users globally and broadcasts presence events.
    """
    PREFIX = "ws:presence:"
    
    async def mark_online(self, user_id: str, device_id: str = "web", metadata: Dict[str, Any] | None = None, ttl_seconds: int = 3600):
        """Marks a user as online with metadata."""
        key = f"{self.PREFIX}{user_id}"
        data = {
            "device": device_id,
            "last_seen": int(time.time()),
            **(metadata or {})
        }
        await cache_service.client_write.hset(key, device_id, json.dumps(data))
        await cache_service.client_write.expire(key, ttl_seconds)
        
        # Publish Event
        from app.core.messaging import nats_service
        if nats_service.is_connected():
            await nats_service.publish(WSSubjects.PRESENCE_ONLINE, {"user_id": user_id, "device": device_id})

    async def mark_offline(self, user_id: str, device_id: str = "web"):
        """Removes a user's device from the online presence."""
        key = f"{self.PREFIX}{user_id}"
        await cache_service.client_write.hdel(key, device_id)
        
        # Publish Event
        from app.core.messaging import nats_service
        if nats_service.is_connected():
            await nats_service.publish(WSSubjects.PRESENCE_OFFLINE, {"user_id": user_id, "device": device_id})
            
        remaining = await cache_service.client_read.hlen(key)  # type: ignore
        if remaining == 0:
            await cache_service.client_write.delete(key)

    async def is_online(self, user_id: str) -> bool:
        """Checks if a user has any active connections globally."""
        key = f"{self.PREFIX}{user_id}"
        return bool(await cache_service.client_read.exists(key) > 0)

    async def get_active_devices(self, user_id: str) -> List[str]:
        """Returns a list of active device IDs for a user."""
        key = f"{self.PREFIX}{user_id}"
        devices = await cache_service.client_read.hkeys(key)  # type: ignore
        return [d.decode() if isinstance(d, bytes) else d for d in devices]

presence_manager = PresenceManager()
