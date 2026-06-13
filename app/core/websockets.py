from typing import Dict, List

import jwt
from fastapi import WebSocket, status

from app.core.config import settings
from app.core.security import ALGORITHM, is_token_blacklisted


class ConnectionManager:
    def __init__(self) -> None:
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, token: str) -> str | None:
        try:
            payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[ALGORITHM])
            user_id = str(payload.get("sub"))
            if payload.get("type") != "access":
                await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid token type")
                return None
        except Exception:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Unauthorized")
            return None

        # G-SEC-02: Check token blacklist before accepting
        if is_token_blacklisted(token):
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Token revoked")
            return None

        await websocket.accept()
        self.active_connections.setdefault(user_id, []).append(websocket)
        return user_id

    def disconnect(self, user_id: str, websocket: WebSocket) -> None:
        if user_id in self.active_connections:
            if websocket in self.active_connections[user_id]:
                self.active_connections[user_id].remove(websocket)
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]

    async def send_personal_message(self, message: dict, user_id: str) -> None:
        for connection in self.active_connections.get(user_id, []):
            try:
                await connection.send_json(message)
            except Exception:
                pass


manager = ConnectionManager()
