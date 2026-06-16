from typing import Any, AsyncGenerator

class ValkeyPubSubMixin:
    """
    Mixin to provide native Publish/Subscribe mechanisms and Streams.
    Requires `self.client_write`, `self.client_pubsub`, `self.serialize`, and `self.deserialize`.
    """
    # --- Pub/Sub ---
    async def publish(self, channel: str, message: Any) -> int:
        payload = self.serialize(message) # type: ignore
        return int(await self.client_write.publish(channel, payload)) # type: ignore

    async def listen(self, channel: str) -> AsyncGenerator[Any, None]:
        # Dedicated pubsub connection
        pubsub = self.client_pubsub.pubsub() # type: ignore
        await pubsub.subscribe(channel)
        
        try:
            async for message in pubsub.listen():
                if message["type"] == "message":
                    yield self.deserialize(message["data"]) # type: ignore
        finally:
            await pubsub.unsubscribe(channel)
            await pubsub.close()

    # --- Streams (Reliable Queues) ---
    async def xadd(self, stream: str, fields: dict) -> str:
        """Append a message to a stream."""
        return str(await self.client_write.xadd(stream, fields)) # type: ignore

    async def xreadgroup(self, group: str, consumer: str, streams: dict, count: int = 10, block: int = 0) -> list:
        """Read from a stream via consumer group."""
        try:
            await self.client_write.xgroup_create(list(streams.keys())[0], group, mkstream=True) # type: ignore
        except Exception:
            pass # Group already exists
            
        return await self.client_write.xreadgroup(group, consumer, streams, count=count, block=block) # type: ignore

    async def xack(self, stream: str, group: str, message_id: str) -> int:
        """Acknowledge a processed message."""
        return int(await self.client_write.xack(stream, group, message_id)) # type: ignore
