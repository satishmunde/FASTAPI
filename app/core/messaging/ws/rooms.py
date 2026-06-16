import time
from typing import List
from app.core.cache.service import cache_service

class RoomManager:
    """
    Valkey-backed WebSocket Room Management.
    Handles dynamic joining/leaving of rooms and Room Metadata.
    """
    PREFIX_MEMBERS = "ws:room_members:"
    PREFIX_META = "ws:room_meta:"

    async def create_room(self, room_id: str, tenant_id: str | None = None):
        """Creates room metadata."""
        meta_key = f"{self.PREFIX_META}{room_id}"
        await cache_service.client_write.hset(meta_key, mapping={
            "created_at": int(time.time()),
            "tenant_id": tenant_id or ""
        })
        await cache_service.client_write.expire(meta_key, 86400)

    async def join_room(self, room_id: str, user_id: str):
        """Adds a user to a global Valkey room set."""
        key = f"{self.PREFIX_MEMBERS}{room_id}"
        await cache_service.client_write.sadd(key, user_id)
        await cache_service.client_write.expire(key, 86400)

    async def leave_room(self, room_id: str, user_id: str):
        """Removes a user from a room. Cleans up if empty."""
        key = f"{self.PREFIX_MEMBERS}{room_id}"
        await cache_service.client_write.srem(key, user_id)
        
        # Room TTL / Cleanup
        members = await cache_service.client_read.scard(key)  # type: ignore
        if members == 0:
            await cache_service.client_write.expire(key, 300) # 5 min TTL
            await cache_service.client_write.expire(f"{self.PREFIX_META}{room_id}", 300)

    async def get_room_members(self, room_id: str) -> List[str]:
        """Gets all user IDs currently in a specific room."""
        key = f"{self.PREFIX_MEMBERS}{room_id}"
        members = await cache_service.client_read.smembers(key)  # type: ignore
        return [m.decode() if isinstance(m, bytes) else m for m in members]

room_manager = RoomManager()
