from typing import Protocol, Any, Optional
from fastapi import WebSocket

class IConnectionManager(Protocol):
    """Interface for managing the lifecycle of WebSocket connections."""
    async def connect(self, websocket: WebSocket, token: str, device_id: str = "web") -> Optional[Any]: ...
    async def disconnect(self, conn: Any) -> None: ...
    async def listen(self, conn: Any) -> None: ...

class IWebSocketBroadcaster(Protocol):
    """Interface for sending and broadcasting messages to users and rooms."""
    async def send_personal_message(self, message: Any, user_id: str) -> None: ...
    async def broadcast_to_room(self, room_id: str, message: Any) -> None: ...
    async def broadcast(self, message: Any) -> None: ...

class IDistributedListener(Protocol):
    """Interface for listening to distributed messages from a broker (e.g., NATS)."""
    async def start_nats_listener(self) -> None: ...

class IWebSocketManager(IConnectionManager, IWebSocketBroadcaster, IDistributedListener, Protocol):
    """
    Enterprise WebSocket Manager Interface.
    Follows Interface Segregation Principle (ISP) by combining Connection Lifecycle, 
    Broadcasting, and Distributed Listening into a single unified protocol.
    """
    pass
