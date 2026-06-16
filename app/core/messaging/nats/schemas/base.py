import time
import uuid
import msgspec
import xxhash


class BaseEvent(msgspec.Struct, kw_only=True):
    """
    Enterprise High-Performance Event Model.
    Embeds Telemetry, Idempotency, and Time-Series data natively.
    """

    event_id: str
    trace_id: str
    correlation_id: str
    version: str = "1.0"
    timestamp: int

    @classmethod
    def create_base(cls, unique_data: str, correlation_id: str | None = None) -> dict:
        """Generates xxhash Deduplication Keys and Telemetry UUIDs."""
        return {
            "event_id": xxhash.xxh64_hexdigest(unique_data + str(time.time())),
            "trace_id": str(uuid.uuid4()),
            "correlation_id": correlation_id or str(uuid.uuid4()),
            "version": "1.0",
            "timestamp": int(time.time() * 1000),
        }
