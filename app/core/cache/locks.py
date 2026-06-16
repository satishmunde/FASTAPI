from contextlib import asynccontextmanager

class ValkeyLockMixin:
    """
    Mixin to provide distributed locking mechanisms.
    Requires `self.client_write` from ValkeyCore.
    """
    @asynccontextmanager
    async def distributed_lock(self, lock_name: str, timeout: int = 10):
        """
        Prevents race conditions across multiple parallel server instances/processes.
        Uses Valkey's atomic SET NX implementation.
        """
        key = f"lock:{lock_name}"
        
        acquired = await self.client_write.set(key, "locked", ex=timeout, nx=True)  # type: ignore
        if not acquired:
            raise RuntimeError(f"Could not acquire lock for {lock_name}")
        
        try:
            yield
        finally:
            await self.client_write.delete(key)  # type: ignore
