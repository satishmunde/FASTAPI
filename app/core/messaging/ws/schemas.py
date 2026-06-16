import time
import msgspec
import xxhash

class WsMessage(msgspec.Struct, kw_only=True):
    event_id: str
    event_type: str
    version: str = "1.0"
    timestamp: int
    payload: dict

    @classmethod
    def create(cls, event_type: str, payload: dict) -> "WsMessage":
        return cls(
            event_id=xxhash.xxh64_hexdigest(str(time.time()) + event_type),
            event_type=event_type,
            timestamp=int(time.time() * 1000),
            payload=payload
        )

class WsAck(msgspec.Struct):
    ack: str  # event_id

class WsAuth(msgspec.Struct):
    token: str
    device: str = "web"
    session_id: str | None = None
    last_event_id: str | None = None
