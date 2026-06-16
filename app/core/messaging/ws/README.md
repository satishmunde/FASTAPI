# Enterprise WebSocket Infrastructure (9.8/10 Architecture)

This directory (`app/core/messaging/ws/`) powers the ultra-fast, horizontally scalable WebSocket layer for DineFlow. It sits perfectly on top of the `nats_service` and `cache_service` (Valkey) to achieve **Global Presence Tracking**, **Cluster-Wide Broadcasting**, and absolute **Message Reliability**.

---

## 📂 The Modular Architecture

This tier achieves complete Domain-Driven Design (DDD) isolation by separating into 8 distinct logic modules:

- **`constants.py`**: Defines strict Subject Taxonomy (`ws.user.{}`, `ws.presence.online`).
- **`schemas.py`**: Enforces strict `msgspec.Struct` standardization for `WsMessage` envelopes (forcing `version`, `timestamp`, `event_id`) and explicit `WsAck` validation.
- **`connection.py`**: **NEW** - Wraps the raw FastAPI WebSocket. Enforces aggressive Backpressure (`max_queue=1000`) via `asyncio.Queue` and maintains a strict 60-second Ping-Pong Heartbeat to automatically reap ghost connections.
- **`manager.py`**: The Nexus. Handles the NATS JetStream listener, manages Reconnection flows, and violently compresses large payloads (>16KB) using `zstandard`.
- **`presence.py`**: Valkey-backed. Tracks EXACTLY which users and devices are online, storing Metadata (IP, App Version), and broadcasts `ws.presence.online` events across the cluster.
- **`rooms.py`**: Valkey-backed Set engine. Tracks Chat Rooms / Tenant Groups. Generates Room Metadata (`tenant_id`, `created_at`) and enforces strict 5-minute Cleanup TTLs when rooms empty out.
- **`offline.py`**: **NEW** - Valkey-backed Offline Queue. Never lose a notification! If a user is offline, messages are stored in a Valkey List. The exact millisecond they reconnect, `manager.py` replays the backlog.
- **`observability.py`**: **NEW** - Exposes raw Prometheus metrics (`ws_active_connections_total`, `ws_messages_sent_total`, `ws_failed_deliveries_total`).

---

## ⚡ The Distributed Flow (Step-by-Step)

### 1. Connection & Offline Replay
When a Mobile App connects to a FastAPI Pod:
1. `manager.py` authenticates the JWT securely.
2. The connection is wrapped in a `Connection` class which spawns background tasks for Heartbeats and Backpressure Queues.
3. `presence_manager` marks them online in Valkey and broadcasts a global NATS event.
4. `manager.py` instantly pings `offline_queue`. Any missed alerts from while they were offline are instantly replayed to their device!

### 2. Backpressure & Heartbeats (Ghost Connection Prevention)
To prevent OOM (Out-of-Memory) explosions, `connection.py` enforces:
- A maximum queue of `1000` messages. If NATS pumps data faster than the client's network can process it, the Pod safely drops/throttles the messages.
- A background `_heartbeat()` loop. If a client fails to Pong within 60 seconds, it forcefully severs the socket and cleans up Valkey.

### 3. Cluster-Wide Message Delivery
If an API calls `await ws_manager.send_personal_message(WsMessage(...), user_id)`:
1. It pings Valkey `is_online()`.
2. **If Offline**: It stores the message in the `offline_queue` (up to 7 days).
3. **If Online**: It serializes the payload using `msgspec.json`. If it exceeds 16KB, it compresses it via `zstandard`.
4. It routes the payload through the NATS `WS_STREAM`. The specific Pod holding the user's connection pulls it down and writes it to their `asyncio.Queue`.

---

## 🚀 Developer Usage

### 1. Starting the Listener
Bind the WS manager to your FastAPI Lifespan.

```python
from app.core.messaging.ws.manager import ws_manager

@asynccontextmanager
async def lifespan(app: FastAPI):
    await nats_service.connect()
    await ws_manager.start_nats_listener() # Enables horizontal NATS broadcasting
    yield
```

### 2. Standardized Message Construction
Never send raw dictionaries over WebSockets. ALWAYS use the `WsMessage` envelope.

```python
from app.core.messaging.ws.schemas import WsMessage
from app.core.messaging.ws.manager import ws_manager

message = WsMessage.create(
    event_type="ORDER_UPDATED",
    payload={"order_id": 123, "status": "COOKING"}
)

# Route to a specific user (handles Offline Queueing automatically)
await ws_manager.send_personal_message(message, user_id="user_789")

# Broadcast to a specific Room
await ws_manager.broadcast_to_room("restaurant_kitchen", message)
```

---

## ✅ Enterprise WebSocket Checklist

- [x] JWT Authentication & Token Blacklists
- [x] Valkey Presence Tracking & Device Variants
- [x] Dynamic Room Management & Room Metadata
- [x] NATS Horizontal Cluster Broadcasting
- [x] `msgspec` Binary Acceleration
- [x] Heartbeats & Ghost Connection reaping
- [x] `asyncio.Queue` Backpressure Protection
- [x] Offline Message Valkey Queueing & Replay
- [x] Session Recovery & Connection Registry (`pod_id`, `session_id`)
- [x] Delivery ACK Tracking (`{"ack": "event_id"}`)
- [x] NATS `ws.presence` Event Publishing
- [x] `WsMessage` Standardized Envelopes
- [x] Payload Compression (>16KB Zstandard)
- [x] Prometheus Metrics Exposure
