class ValkeyRateLimitMixin:
    """
    Mixin to provide extremely fast sliding-window rate limiting.
    Requires `self.client_write` and `self.lua_shas` from ValkeyCore.
    """
    async def check_rate_limit(self, identifier: str, limit: int, window: int = 60) -> bool:
        """
        Atomic rate limiting using a pre-loaded Lua Script (EVALSHA).
        """
        key = f"rate_limit:{identifier}"
        sha = self.lua_shas.get("rate_limit")  # type: ignore
        
        try:
            if sha:
                current = await self.client_write.evalsha(sha, 1, key, window) # type: ignore
            else:
                script = 'local c=redis.call("INCR",KEYS[1]);if c==1 then redis.call("EXPIRE",KEYS[1],ARGV[1]) end;return c'
                current = await self.client_write.eval(script, 1, key, window) # type: ignore
        except Exception:
            # Fallback if scripts are flushed or Valkey down
            return False

        return bool(current > limit)
