import ssl
import msgspec
import zstandard as zstd
from nats.aio.client import Client as NATS
from tenacity import retry, stop_after_attempt, wait_exponential
from app.core.setup.config import settings
from app.core.messaging.nats.constants import Config
from app.core.messaging.nats.observability import NATS_CONNECTION_STATUS, NATS_RECONNECTS
from app.core.observability.logging import get_logger

logger = get_logger(__name__)


class NatsConnection:
    """
    Ultimate Core NATS Connection.
    Features: Tenacity Resilience, Prometheus Metrics, Msgpack Serialization, Zstandard Compression.
    """

    def __init__(self, url: str = settings.NATS_URL):
        self.url = url
        self.nc: NATS = NATS()
        self.nats_down: bool = True

        # 1. msgspec + msgpack (20-50% faster than JSON)
        self.encoder = msgspec.msgpack.Encoder()
        self.decoder = msgspec.msgpack.Decoder()

        # 2. Memory-Aware Zstandard Compression
        self.zstd_compressor = zstd.ZstdCompressor(level=3)
        self.zstd_decompressor = zstd.ZstdDecompressor()

    async def _reconnect_cb(self):
        NATS_RECONNECTS.inc()
        NATS_CONNECTION_STATUS.set(1)
        self.nats_down = False
        logger.warning(
            f"Reconnected to NATS at {getattr(self.nc.connected_url, 'netloc', 'unknown')}"
        )

    async def _disconnect_cb(self):
        NATS_CONNECTION_STATUS.set(0)
        self.nats_down = True
        logger.error("Disconnected from NATS!")

    # 3. Tenacity Circuit Breaker & Exponential Backoff
    @retry(stop=stop_after_attempt(10), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def connect(self, tls_cert: str | None = None, tls_key: str | None = None):
        """Connects to NATS with Extreme Resiliency."""
        if self.nc.is_connected:
            return

        ssl_ctx = None
        if tls_cert and tls_key:
            ssl_ctx = ssl.create_default_context(purpose=ssl.Purpose.SERVER_AUTH)
            ssl_ctx.load_cert_chain(certfile=tls_cert, keyfile=tls_key)

        try:
            await self.nc.connect(
                self.url,
                name=Config.CLIENT_NAME,
                max_reconnect_attempts=-1,
                reconnect_time_wait=2,
                ping_interval=20,
                max_outstanding_pings=3,
                tls=ssl_ctx,
                reconnected_cb=self._reconnect_cb,
                disconnected_cb=self._disconnect_cb,
            )
            self.nats_down = False
            NATS_CONNECTION_STATUS.set(1)
            logger.info("Connected to NATS natively", url=self.url)
        except Exception as e:
            self.nats_down = True
            NATS_CONNECTION_STATUS.set(0)
            logger.error(f"NATS Connection failed: {e}")
            raise  # Let Tenacity handle the retry

    async def close(self):
        if self.nc.is_connected:
            await self.nc.drain()
            self.nats_down = True
            NATS_CONNECTION_STATUS.set(0)

    def is_connected(self) -> bool:
        """Returns True if the underlying NATS client is connected and ready."""
        return not self.nats_down and self.nc.is_connected

    # Fast Serialization Pipeline
    def serialize(self, value: msgspec.Struct | dict | list | str | int) -> bytes:
        data = self.encoder.encode(value)
        if len(data) > 10240:  # Auto Zstandard > 10KB
            return b"ZSTD:" + self.zstd_compressor.compress(data)
        return data

    def deserialize(self, value: bytes) -> msgspec.Struct | dict | list | str | int:
        if not value:
            return {}
        if value.startswith(b"ZSTD:"):
            value = self.zstd_decompressor.decompress(value[5:])
        return self.decoder.decode(value)  # type: ignore
