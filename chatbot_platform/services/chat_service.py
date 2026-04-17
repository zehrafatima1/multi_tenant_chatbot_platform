"""
services/chat_service.py
========================
Orchestrates a single chat turn:
  1. Load history from Redis
  2. Run agent loop
  3. Persist both turns back to Redis
"""

from __future__ import annotations

import logging

from core.agent import AIAgent
from core.memory import RedisMemory

logger = logging.getLogger(__name__)


class ChatService:
    def __init__(self, agent: AIAgent, memory: RedisMemory) -> None:
        self.agent = agent
        self.memory = memory

    async def chat(
        self,
        tenant_id: str,
        session_id: str,
        user_message: str,
    ) -> str:
        # 1. Fetch history
        history = await self.memory.get_history(tenant_id, session_id)

        # 2. Run agent
        response = await self.agent.execute(
            tenant_id=tenant_id,
            user_input=user_message,
            chat_history=history,
        )

        # 3. Persist both turns
        await self.memory.append(tenant_id, session_id, "user", user_message)
        await self.memory.append(tenant_id, session_id, "assistant", response)

        logger.debug("Chat turn: tenant=%s session=%s", tenant_id, session_id)
        return response

    async def get_history(self, tenant_id: str, session_id: str) -> list[dict]:
        return await self.memory.get_history(tenant_id, session_id)

    async def clear_session(self, tenant_id: str, session_id: str) -> None:
        await self.memory.clear(tenant_id, session_id)
