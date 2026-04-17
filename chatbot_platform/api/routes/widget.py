"""
api/routes/widget.py
====================
Public endpoints consumed by the embeddable widget.js running on customer sites.
These routes require NO authentication — the tenant is identified by slug.

Security model:
  - Widget config   → read-only public branding (no PII)
  - Widget chat     → rate-limited (20 req/min per IP), scoped to tenant slug
  - Widget session  → anonymous session_id generated client-side
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy import select

from api.deps import Memory, get_embedder
from config.settings import get_settings
from core.agent import AIAgent
from core.tool_registry import ToolRegistry
from db.database import AsyncSessionFactory
from db.schema import Tenant
from services.chat_service import ChatService

logger = logging.getLogger(__name__)
settings = get_settings()

router = APIRouter(prefix="/api/widget", tags=["widget"])
limiter = Limiter(key_func=get_remote_address)


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class WidgetConfig(BaseModel):
    """Public branding config returned to the widget — no sensitive fields."""
    bot_name: str
    primary_color: str
    secondary_color: str
    welcome_message: str
    placeholder_text: str


class WidgetChatRequest(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=255)
    message:    str = Field(..., min_length=1, max_length=2048)
    tenant_id:  str = Field(..., description="Tenant slug (not UUID)")


class WidgetChatResponse(BaseModel):
    message: str
    session_id: str


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _get_tenant_by_slug(slug: str) -> Tenant:
    """Look up a tenant by their public slug. Raises 404 if not found."""
    async with AsyncSessionFactory() as db:
        result = await db.execute(
            select(Tenant).where(Tenant.slug == slug, Tenant.is_active == True)  # noqa: E712
        )
        tenant = result.scalar_one_or_none()
    if not tenant:
        raise HTTPException(status_code=404, detail="Chatbot not found.")
    return tenant


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.get("/config/{slug}", response_model=WidgetConfig)
async def get_widget_config(slug: str):
    """
    Public endpoint — returns chatbot branding for a given tenant slug.
    Called by widget.js on page load to apply the tenant's colours/name.
    """
    tenant = await _get_tenant_by_slug(slug)
    return WidgetConfig(
        bot_name        = tenant.bot_name        or "Assistant",
        primary_color   = tenant.primary_color   or "#6366f1",
        secondary_color = tenant.secondary_color or "#ffffff",
        welcome_message = tenant.welcome_message or "Hi! How can I help you today?",
        placeholder_text= tenant.placeholder_text or "Type your message...",
    )


@router.post("/chat", response_model=WidgetChatResponse)
@limiter.limit("20/minute")
async def widget_chat(request: Request, body: WidgetChatRequest, memory: Memory):
    """
    Public chat endpoint for the embeddable widget.
    Rate-limited to 20 requests/minute per IP.
    Uses the tenant slug (body.tenant_id) instead of a JWT token.
    """
    tenant = await _get_tenant_by_slug(body.tenant_id)
    tenant_id = str(tenant.id)

    embedder = get_embedder()

    async with AsyncSessionFactory() as db:
        registry = ToolRegistry.build_default(db_session=db, embedder=embedder)
        agent = AIAgent(
            registry=registry,
            bot_name=tenant.bot_name or "Assistant",
            org_name=tenant.name,
            system_instructions=tenant.system_instructions,
        )
        svc = ChatService(agent=agent, memory=memory)
        response = await svc.chat(
            tenant_id=tenant_id,
            session_id=body.session_id,
            user_message=body.message,
        )

    logger.info("Widget chat: slug=%s session=%s", body.tenant_id, body.session_id)
    return WidgetChatResponse(message=response, session_id=body.session_id)
