import asyncio
import time
from fastapi import WebSocket, WebSocketDisconnect
from app.core.observability.logging import get_logger
from app.core.messaging.ws.observability import ws_messages_sent, ws_failed_deliveries

logger = get_logger(__name__)

class Connection:
    """
    Wraps a FastAPI WebSocket with Backpressure Protection, Heartbeats, and ACKs.
    """
    def __init__(self, websocket: WebSocket, user_id: str, device_id: str, max_queue: int = 1000):
        self.websocket = websocket
        self.user_id = user_id
        self.device_id = device_id
        self.queue: asyncio.Queue[bytes] = asyncio.Queue(maxsize=max_queue)
        self.last_pong = time.time()
        self.worker_task: asyncio.Task | None = None
        self.heartbeat_task: asyncio.Task | None = None
        self.is_closed = False

    async def start(self):
        """Starts the background worker to consume from the backpressure queue."""
        self.worker_task = asyncio.create_task(self._worker())
        self.heartbeat_task = asyncio.create_task(self._heartbeat())

    async def stop(self):
        self.is_closed = True
        if self.worker_task:
            self.worker_task.cancel()
        if self.heartbeat_task:
            self.heartbeat_task.cancel()
        try:
            await self.websocket.close()
        except Exception:
            pass

    async def enqueue(self, data: bytes):
        """Pushes data to the queue. Throttles or drops if full."""
        if self.is_closed:
            return
            
        try:
            self.queue.put_nowait(data)
        except asyncio.QueueFull:
            ws_failed_deliveries.inc()
            logger.warning(f"WebSocket backpressure full for {self.user_id}. Dropping message.")

    async def _worker(self):
        """Background loop reading from queue and sending over WebSocket."""
        try:
            while not self.is_closed:
                data = await self.queue.get()
                await self.websocket.send_bytes(data)
                ws_messages_sent.inc()
                self.queue.task_done()
        except asyncio.CancelledError:
            pass
        except WebSocketDisconnect:
            await self.stop()
        except Exception as e:
            logger.error("Error in websocket worker", error=str(e))
            await self.stop()

    async def _heartbeat(self):
        """Monitors client pongs. Force disconnects ghost connections."""
        try:
            while not self.is_closed:
                await asyncio.sleep(30)
                # If no pong in last 60 seconds, assume dead connection
                if time.time() - self.last_pong > 60:
                    logger.warning(f"Ghost connection detected for {self.user_id}. Disconnecting.")
                    await self.stop()
                    break
                await self.enqueue(b'{"type": "ping"}')
        except asyncio.CancelledError:
            pass
        except Exception:
            await self.stop()

    def update_pong(self):
        self.last_pong = time.time()
