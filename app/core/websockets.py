from typing import Dict, List
from fastapi import WebSocket, status
import jwt
from app.core.config import settings
from app.core.security import ALGORITHM


class ConnectionManager:
    def __init__(self):
        # Maps user_id string to a list of active WebSockets (allows multi-tab support!)
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, token: str) -> str:
        """Validate token, accept socket, and register connection"""
        await websocket.accept()
        try:
            # Decode token
            payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[ALGORITHM])
            user_id = str(payload.get("sub"))
            token_type = payload.get("type")
            
            if token_type != "access":
                await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid token type")
                return None
                
            if user_id not in self.active_connections:
                self.active_connections[user_id] = []
            self.active_connections[user_id].append(websocket)
            return user_id
        except Exception:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Unauthorized")
            return None

    def disconnect(self, user_id: str, websocket: WebSocket):
        """Unregister active socket connection"""
        if user_id in self.active_connections:
            if websocket in self.active_connections[user_id]:
                self.active_connections[user_id].remove(websocket)
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]

    async def send_personal_message(self, message: dict, user_id: str):
        """Send message to a specific user (on all active connections/tabs)"""
        if user_id in self.active_connections:
            for connection in self.active_connections[user_id]:
                try:
                    await connection.send_json(message)
                except Exception:
                    pass

    async def broadcast(self, message: dict):
        """Send message to all active clients globally"""
        for user_id, connections in self.active_connections.items():
            for connection in connections:
                try:
                    await connection.send_json(message)
                except Exception:
                    pass


manager = ConnectionManager()
