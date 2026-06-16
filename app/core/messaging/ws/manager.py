import asyncio
import jwt
import msgspec
import zstandard as zstd
from typing import Dict, List, Any
from fastapi import WebSocket, status, WebSocketDisconnect
from nats.aio.msg import Msg

from app.core.setup.config import settings
from app.features.auth.security import ALGORITHM, is_token_blacklisted
from app.core.messaging.ws.constants import WSSubjects
from app.core.messaging.ws.presence import presence_manager
from app.core.messaging.ws.rooms import room_manager
from app.core.messaging.nats.interfaces import IMessageBroker
from app.core.messaging.ws.connection import Connection
from app.core.messaging.ws.offline import offline_queue
from app.core.messaging.ws.schemas import WsMessage
import uuid
from app.core.observability.logging import get_logger
from app.core.messaging.ws.observability import ws_active_connections, ws_messages_received

logger = get_logger(__name__)
POD_ID = uuid.uuid4().hex

class ConnectionManager:
    """
    Enterprise WebSocket Manager.
    Integrates NATS, Valkey Presence, Backpressure, Offline Queues, and ACKs.
    """
    def __init__(self, nats_client: IMessageBroker | None = None) -> None:
        self.active_connections: Dict[str, List[Connection]] = {}
        self.decoder = msgspec.json.Decoder()
        self.cctx = zstd.ZstdCompressor(level=3)
        self.nats_client = nats_client

    async def start_nats_listener(self) -> None:
        """Listen to NATS for messages destined for websockets across the cluster."""
        if not self.nats_client or not self.nats_client.is_connected():
            return

        async def message_handler(msg: Msg) -> None:
            subject = msg.subject
            try:
                data = self.decoder.decode(msg.data)
                parts = subject.split(".")

                if len(parts) >= 3 and parts[1] == "user":
                    target_user_id = parts[2]
                    asyncio.create_task(self._send_local(data, target_user_id))
                elif len(parts) >= 3 and parts[1] == "room":
                    target_room_id = parts[2]
                    asyncio.create_task(self._broadcast_room_local(data, target_room_id))
                elif len(parts) >= 2 and parts[1] == "broadcast":
                    asyncio.create_task(self._broadcast_local(data))
            except Exception as e:
                logger.error("Error handling NATS ws message", error=str(e))

        try:
            await self.nats_client.subscribe(WSSubjects.ALL, callback=message_handler)
            logger.info("WebSocket manager globally subscribed to NATS 'ws.>'")
        except Exception as e:
            logger.error("Failed to subscribe WS manager to NATS", error=str(e))

    async def connect(self, websocket: WebSocket, token: str, device_id: str = "web") -> Connection | None:
        """Authenticates, accepts the connection, and registers presence."""
        try:
            payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[ALGORITHM])
            user_id = str(payload.get("sub"))
        except Exception:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Unauthorized")
            return None

        if is_token_blacklisted(token):
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Token revoked")
            return None

        await websocket.accept()
        
        conn = Connection(websocket, user_id, device_id)
        await conn.start()
        
        self.active_connections.setdefault(user_id, []).append(conn)
        ws_active_connections.inc()
        
        # Valkey Presence + Metadata + Connection Registry
        metadata = {
            "ip": websocket.client.host if websocket.client else "",
            "pod_id": POD_ID,
            "session_id": str(uuid.uuid4())
        }
        await presence_manager.mark_online(user_id, device_id, metadata=metadata)
        
        # Session Recovery & Replay Offline Messages
        offline_msgs = await offline_queue.replay_and_clear(user_id)
        for msg in offline_msgs:
            await self._send_local(msg, user_id)
            
        return conn

    async def disconnect(self, conn: Connection) -> None:
        """Removes the connection and unregisters Valkey presence."""
        await conn.stop()
        
        user_id = conn.user_id
        if user_id in self.active_connections:
            if conn in self.active_connections[user_id]:
                self.active_connections[user_id].remove(conn)
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]
                
        ws_active_connections.dec()
        await presence_manager.mark_offline(user_id, conn.device_id)

    async def listen(self, conn: Connection):
        """Main loop listening to client messages (ACKs, Pongs)."""
        try:
            while True:
                data = await conn.websocket.receive_text()
                ws_messages_received.inc()
                
                # Check for Ping/Pong
                if '"type": "pong"' in data or '"type":"pong"' in data:
                    conn.update_pong()
                    continue
                    
                # Delivery ACKs Tracking
                if '"ack":' in data:
                    # Parse the WsAck
                    try:
                        ack_payload = msgspec.json.decode(data, type=dict)
                        event_id = ack_payload.get("ack")
                        if event_id:
                            logger.debug(f"Message {event_id} explicitly acknowledged by {conn.user_id}")
                            # In a full system, you would update Postgres/Valkey state here to 'Acknowledged'
                    except Exception:
                        pass
                
        except WebSocketDisconnect:
            await self.disconnect(conn)
        except Exception as e:
            logger.error("Error in websocket listen loop", error=str(e))
            await self.disconnect(conn)

    # --- NATS DISTRIBUTED SENDING ---

    def _prepare_payload(self, message: Any) -> bytes:
        """Serializes and optionally compresses large payloads (>16KB)."""
        raw = msgspec.json.encode(message)
        if len(raw) > 16384:
            return b"ZSTD:" + self.cctx.compress(raw)
        return raw

    async def send_personal_message(self, message: WsMessage, user_id: str) -> None:
        """Sends a message via NATS. If user is offline, queues it in Valkey."""
        if not await presence_manager.is_online(user_id):
            await offline_queue.push_offline(user_id, message)
            return

        if self.nats_client and self.nats_client.is_connected():
            await self.nats_client.publish(f"{WSSubjects.USER_PREFIX}{user_id}", self._prepare_payload(message))
        else:
            await self._send_local(message, user_id)

    async def broadcast_to_room(self, room_id: str, message: WsMessage) -> None:
        if self.nats_client and self.nats_client.is_connected():
            await self.nats_client.publish(f"ws.room.{room_id}", self._prepare_payload(message))
        else:
            await self._broadcast_room_local(message, room_id)

    async def broadcast(self, message: WsMessage) -> None:
        if self.nats_client and self.nats_client.is_connected():
            await self.nats_client.publish(WSSubjects.BROADCAST, self._prepare_payload(message))
        else:
            await self._broadcast_local(message)

    # --- LOCAL EXECUTION ---

    async def _send_local(self, message: Any, user_id: str) -> None:
        connections = self.active_connections.get(user_id, [])
        if not connections:
            return
        
        raw_msg = message if isinstance(message, bytes) else msgspec.json.encode(message)
        for conn in connections:
            await conn.enqueue(raw_msg)

    async def _broadcast_room_local(self, message: Any, room_id: str) -> None:
        members = await room_manager.get_room_members(room_id)
        if not members:
            return
            
        raw_msg = message if isinstance(message, bytes) else msgspec.json.encode(message)
        for member in members:
            connections = self.active_connections.get(member, [])
            for conn in connections:
                await conn.enqueue(raw_msg)

    async def _broadcast_local(self, message: Any) -> None:
        raw_msg = message if isinstance(message, bytes) else msgspec.json.encode(message)
        for connections in self.active_connections.values():
            for conn in connections:
                await conn.enqueue(raw_msg)

