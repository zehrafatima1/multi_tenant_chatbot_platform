"""
core/memory.py
==============
Redis-backed sliding-window conversation memory.
Each session is stored as a Redis list; only the last N messages are kept.
"""

from __future__ import annotations

import json
import logging

import redis.asyncio as aioredis

from config.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class RedisMemory:
    def __init__(
        self,
        redis_url: str | None = None,
        *,
        ttl: int | None = None,
        window_size: int | None = None,
    ) -> None:
        self._redis_url = redis_url or settings.REDIS_URL
        self.ttl = ttl or settings.REDIS_TTL
        self.window_size = window_size or settings.REDIS_WINDOW_SIZE
        self._client: aioredis.Redis | None = None

    # ------------------------------------------------------------------
    # Connection management
    # ------------------------------------------------------------------

    async def connect(self) -> None:
        self._client = aioredis.from_url(
            self._redis_url,
            decode_responses=True,
            max_connections=20,
        )

    async def close(self) -> None:
        if self._client:
            await self._client.aclose()

    @property
    def client(self) -> aioredis.Redis:
        if self._client is None:
            raise RuntimeError("RedisMemory not connected — call connect() first.")
        return self._client

    # ------------------------------------------------------------------
    # Key helper
    # ------------------------------------------------------------------

    @staticmethod
    def _key(tenant_id: str, session_id: str) -> str:
        return f"chat:{tenant_id}:{session_id}"

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    async def get_history(
        self, tenant_id: str, session_id: str
    ) -> list[dict[str, str]]:
        """Return the full sliding window as a list of message dicts."""
        raw = await self.client.lrange(self._key(tenant_id, session_id), 0, -1)
        messages: list[dict[str, str]] = []
        for item in raw:
            try:
                messages.append(json.loads(item))
            except json.JSONDecodeError:
                logger.warning("Corrupt message in Redis key skipped.")
        return messages

    async def append(
        self, tenant_id: str, session_id: str, role: str, content: str
    ) -> None:
        """Append a message and trim to window_size."""
        key = self._key(tenant_id, session_id)
        payload = json.dumps({"role": role, "content": content})
        async with self.client.pipeline(transaction=True) as pipe:
            pipe.rpush(key, payload)
            pipe.ltrim(key, -self.window_size, -1)
            pipe.expire(key, self.ttl)
            await pipe.execute()

    async def clear(self, tenant_id: str, session_id: str) -> None:
        await self.client.delete(self._key(tenant_id, session_id))

    async def session_exists(self, tenant_id: str, session_id: str) -> bool:
        return bool(await self.client.exists(self._key(tenant_id, session_id)))
