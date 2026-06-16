import asyncio
import time
import random
import xxhash
import msgspec
import zstandard as zstd
from typing import Any, List, Dict, Optional, Coroutine, Callable
from collections import Counter
from bitarray import bitarray
import mmh3
from valkey.asyncio import Valkey

from app.core.setup.config import settings
from app.core.observability.logging import get_logger

logger = get_logger(__name__)

# msgspec is 20-50% faster than msgpack and uses 30% less memory
_encoder = msgspec.msgpack.Encoder()
_decoder = msgspec.msgpack.Decoder()

class ValkeyCore:
    def __init__(self, url: str = settings.VALKEY_URL, max_connections: int = 1000):
        # Read Replica Routing & Dedicated Pools
        self.client_write = Valkey.from_url(url, max_connections=max_connections, decode_responses=False, protocol=3, socket_keepalive=True)
        # In a real cluster, these would be different replica URLs
        self.client_reads = [
            Valkey.from_url(url, max_connections=max_connections, decode_responses=False, protocol=3, socket_keepalive=True),
            Valkey.from_url(url, max_connections=max_connections, decode_responses=False, protocol=3, socket_keepalive=True)
        ]
        self.client_pubsub = Valkey.from_url(url, max_connections=100, decode_responses=False, protocol=3, socket_keepalive=True)

        self.zstd_compressor = zstd.ZstdCompressor(level=3)
        self.zstd_decompressor = zstd.ZstdDecompressor()

        # L1 Cache & Metrics
        from cachetools import TTLCache
        self.l1_cache: TTLCache = TTLCache(maxsize=10000, ttl=60)
        self.metrics = {"l1_hits": 0, "l2_hits": 0, "misses": 0, "circuit_breaks": 0}
        self.hot_keys: Counter = Counter()

        # SingleFlight & Circuit Breaker
        self._singleflight_tasks: Dict[str, asyncio.Task] = {}
        self.valkey_down = False

        # Bloom Filter (Cache Penetration Protection)
        self.bloom_filter = bitarray(1000000)
        self.bloom_filter.setall(0)

        # Lua SHA Registry
        self.lua_shas: Dict[str, str] = {}

    @property
    def client_read(self) -> Valkey:
        import typing
        return typing.cast(Valkey, random.choice(self.client_reads))

    async def ping(self):
        """Connection Pre-Warming & Lua Script Preloading."""
        try:
            await self.client_write.ping()
            for c in self.client_reads:
                await c.ping()
            await self.client_pubsub.ping()
            self.valkey_down = False
            await self._preload_lua_scripts()
        except Exception as e:
            logger.error(f"Valkey pre-warm failed: {e}")
            self.valkey_down = True

    async def _preload_lua_scripts(self):
        scripts = {
            "rate_limit": """
                local current = redis.call("INCR", KEYS[1])
                if current == 1 then redis.call("EXPIRE", KEYS[1], ARGV[1]) end
                return current
            """,
            "counter": """
                local current = redis.call("INCRBY", KEYS[1], ARGV[1])
                return current
            """
        }
        for name, script in scripts.items():
            sha = await self.client_write.script_load(script)
            self.lua_shas[name] = sha

    def _add_to_bloom(self, key: str):
        for i in range(3):
            digest = mmh3.hash(key, i) % 1000000
            self.bloom_filter[digest] = 1

    def _check_bloom(self, key: str) -> bool:
        for i in range(3):
            digest = mmh3.hash(key, i) % 1000000
            if self.bloom_filter[digest] == 0:
                return False
        return True

    def serialize(self, value: Any) -> bytes:
        if isinstance(value, bytes):
            return value
        elif isinstance(value, str):
            return value.encode('utf-8')
        elif isinstance(value, int):
            return str(value).encode('utf-8')
        
        # msgspec encoder
        data = _encoder.encode(value)
        # Memory-Aware Compression
        if len(data) > 10240:  # Auto compress if > 10KB
            data = self.zstd_compressor.compress(data)
            # Add a prefix so we know it's compressed
            data = b"ZSTD:" + data
        return data

    def deserialize(self, value: bytes) -> Any:
        if not value:
            return None
        if value.startswith(b"ZSTD:"):
            value = self.zstd_decompressor.decompress(value[5:])
        try:
            return _decoder.decode(value)
        except Exception:
            try:
                return value.decode('utf-8')
            except Exception:
                return value

    async def singleflight(self, key: str, func: Callable, *args, **kwargs) -> Any:
        """Prevents Cache Stampede by coalescing concurrent misses."""
        if key in self._singleflight_tasks:
            return await self._singleflight_tasks[key]

        async def _wrapper():
            try:
                res = await func(*args, **kwargs)
                return res
            finally:
                self._singleflight_tasks.pop(key, None)

        task = asyncio.create_task(_wrapper())
        self._singleflight_tasks[key] = task
        return await task

    async def get(self, key: str) -> Any:
        self.hot_keys[key] += 1
        
        # L1 Cache
        if key in self.l1_cache:
            self.metrics["l1_hits"] += 1
            return self.l1_cache[key]
            
        # Circuit Breaker & Bloom Filter
        if self.valkey_down:
            self.metrics["circuit_breaks"] += 1
            return None
        if not self._check_bloom(key):
            return None

        try:
            value = await self.client_read.get(key)
            if value:
                self.metrics["l2_hits"] += 1
                result = self.deserialize(value)
                self.l1_cache[key] = result
                return result
            else:
                self.metrics["misses"] += 1
                return None
        except Exception:
            self.valkey_down = True
            return None

    async def set(self, key: str, value: Any, ex: Optional[int] = 3600) -> None:
        self._add_to_bloom(key)
        self.l1_cache[key] = value
        if self.valkey_down:
            return
        try:
            await self.client_write.set(key, self.serialize(value), ex=ex)
        except Exception:
            self.valkey_down = True

    async def delete(self, key: str) -> None:
        self.l1_cache.pop(key, None)
        if not self.valkey_down:
            # UNLINK is non-blocking, much faster than DEL
            await self.client_write.unlink(key)

    async def mget(self, keys: List[str]) -> List[Any]:
        if not keys or self.valkey_down:
            return []
        values = await self.client_read.mget(keys)
        return [self.deserialize(v) if v else None for v in values]

    async def pipeline_set(self, data: Dict[str, Any], ex: Optional[int] = 3600) -> None:
        if not data or self.valkey_down:
            return
        for k, v in data.items():
            self.l1_cache[k] = v
            self._add_to_bloom(k)
        async with self.client_write.pipeline(transaction=False) as pipe:
            for k, v in data.items():
                pipe.set(k, self.serialize(v), ex=ex)
            await pipe.execute()

    async def bulk_unlink_prefix(self, prefix: str) -> int:
        """Bulk non-blocking delete via SCAN and UNLINK."""
        if self.valkey_down:
            return 0
        deleted = 0
        async for key in self.client_write.scan_iter(f"{prefix}*"):
            await self.client_write.unlink(key)
            self.l1_cache.pop(key.decode('utf-8') if isinstance(key, bytes) else key, None)
            deleted += 1
        return deleted

    async def execute_parallel(self, coroutines: List[Coroutine]) -> List[Any]:
        return await asyncio.gather(*coroutines)

    def shorten_key(self, prefix: str, identifier: str) -> str:
        """xxHash for extreme speed and low collision."""
        if len(identifier) > 32:
            identifier = xxhash.xxh64_hexdigest(identifier)
        return f"{prefix}:{identifier}"

    async def benchmark(self):
        """Measures ops/sec for tuning."""
        if self.valkey_down:
            return "Valkey is down"
        start = time.time()
        async with self.client_write.pipeline(transaction=False) as pipe:
            for i in range(10000):
                pipe.set(f"bench:{i}", b"x")
            await pipe.execute()
        duration = time.time() - start
        return {"pipeline_set_10k_ops_sec": int(10000 / duration)}

    def pool_telemetry(self) -> Dict[str, Any]:
        """Expose Connection Pool Telemetry."""
        try:
            write_pool = self.client_write.connection_pool
            return {
                "write_pool_active": write_pool.get_connection_kwargs().get("max_connections", 0), # type: ignore
                "write_pool_in_use": len(write_pool._in_use_connections), # type: ignore
                "write_pool_available": len(write_pool._available_connections), # type: ignore
                "read_replicas_count": len(self.client_reads),
                "valkey_down": self.valkey_down
            }
        except Exception:
            return {"error": "Telemetry not available"}
