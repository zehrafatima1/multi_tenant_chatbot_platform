"""
api/routes/chat.py
==================
Chat endpoints — send a message, get history, clear session.
"""

from __future__ import annotations

from fastapi import APIRouter

from api.deps import Agent, CurrentTenant, DB, Memory
from api.schemas import (
    ChatHistoryResponse,
    ChatRequest,
    ChatResponse,
    HistoryMessage,
)
from services.chat_service import ChatService

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
async def send_message(
    body: ChatRequest,
    tenant: CurrentTenant,
    agent: Agent,
    memory: Memory,
):
    svc = ChatService(agent=agent, memory=memory)
    response = await svc.chat(
        tenant_id=str(tenant.id),
        session_id=body.session_id,
        user_message=body.message,
    )
    return ChatResponse(
        session_id=body.session_id,
        message=response,
        tenant_id=str(tenant.id),
    )


@router.get("/{session_id}/history", response_model=ChatHistoryResponse)
async def get_history(
    session_id: str,
    tenant: CurrentTenant,
    memory: Memory,
):
    raw = await memory.get_history(str(tenant.id), session_id)
    messages = [HistoryMessage(role=m["role"], content=m["content"]) for m in raw]
    return ChatHistoryResponse(session_id=session_id, messages=messages)


@router.delete("/{session_id}", status_code=204)
async def clear_session(
    session_id: str,
    tenant: CurrentTenant,
    memory: Memory,
):
    await memory.clear(str(tenant.id), session_id)
