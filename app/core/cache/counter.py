class ValkeyCounterMixin:
    """
    Mixin to provide distributed counters via Lua.
    Requires `self.client_write` and `self.lua_shas`.
    """
    async def increment(self, key: str, amount: int = 1) -> int:
        sha = self.lua_shas.get("counter")  # type: ignore
        if sha:
            return int(await self.client_write.evalsha(sha, 1, key, amount)) # type: ignore
        else:
            return int(await self.client_write.incrby(key, amount)) # type: ignore

    async def decrement(self, key: str, amount: int = 1) -> int:
        return await self.increment(key, -amount)
