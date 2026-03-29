import json
import redis.asyncio as redis
from typing import List, Dict, Optional

class RedisMemory:
    def __init__(self, redis_url: str, ttl: int = 86400, window_size: int = 10):
        """
        :param ttl: Time-to-live in seconds (default 24h)
        :param window_size: Number of messages to keep in history
        """
        self.connection = redis.from_url(redis_url, decode_responses=True)
        self.ttl = ttl
        self.window_size = window_size

    def _get_key(self, tenant_id: str, session_id: str) -> str:
        return f"mem:{tenant_id}:{session_id}"

    async def get_history(self, tenant_id: str, session_id: str) -> List[Dict]:
        """Retrieves the last N messages for a session."""
        key = self._get_key(tenant_id, session_id)
        raw_messages = await self.connection.lrange(key, 0, -1)
        return [json.loads(m) for m in raw_messages]

    async def add_message(self, tenant_id: str, session_id: str, role: str, content: str):
        """Adds a message and prunes the list to the window size."""
        key = self._get_key(tenant_id, session_id)
        message = json.dumps({"role": role, "content": content})
        
        async with self.connection.pipeline(transaction=True) as pipe:
            # Push to the right (end of list)
            pipe.rpush(key, message)
            # Keep only the last N elements
            pipe.ltrim(key, -self.window_size, -1)
            # Refresh expiration
            pipe.expire(key, self.ttl)
            await pipe.execute()

    async def clear_history(self, tenant_id: str, session_id: str):
        key = self._get_key(tenant_id, session_id)
        await self.connection.delete(key)