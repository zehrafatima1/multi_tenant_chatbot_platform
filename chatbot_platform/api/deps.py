"""
api/deps.py
===========
FastAPI dependency functions shared across all routes.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from config.settings import get_settings
from core.agent import AIAgent
from core.memory import RedisMemory
from core.tool_registry import ToolRegistry
from db.database import get_db
from db.schema import Tenant
from ingestion.embedder import Embedder
from services.tenant_service import TenantService

settings = get_settings()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

# ---------------------------------------------------------------------------
# Shared singletons (created once at startup, injected everywhere)
# ---------------------------------------------------------------------------

_memory: RedisMemory | None = None
_embedder: Embedder | None = None


def set_memory(m: RedisMemory) -> None:
    global _memory
    _memory = m


def set_embedder(e: Embedder) -> None:
    global _embedder
    _embedder = e


def get_memory() -> RedisMemory:
    if _memory is None:
        raise RuntimeError("RedisMemory not initialised.")
    return _memory


def get_embedder() -> Embedder:
    if _embedder is None:
        raise RuntimeError("Embedder not initialised.")
    return _embedder


# ---------------------------------------------------------------------------
# JWT helpers
# ---------------------------------------------------------------------------

def create_access_token(tenant_id: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    payload = {"sub": tenant_id, "exp": expire}
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def _decode_token(token: str) -> str:
    """Returns tenant_id or raises 401."""
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM]
        )
        tenant_id: str | None = payload.get("sub")
        if not tenant_id:
            raise ValueError("Missing sub claim")
        return tenant_id
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")


# ---------------------------------------------------------------------------
# Route dependencies
# ---------------------------------------------------------------------------

async def get_current_tenant(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Tenant:
    tenant_id = _decode_token(token)
    svc = TenantService(db)
    tenant = await svc.get_by_id(tenant_id)
    if not tenant or not tenant.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Tenant not found")
    return tenant


async def get_agent(
    db: Annotated[AsyncSession, Depends(get_db)],
    tenant: Annotated[Tenant, Depends(get_current_tenant)],
) -> AIAgent:
    embedder = get_embedder()
    registry = ToolRegistry.build_default(db_session=db, embedder=embedder)
    return AIAgent(
        registry=registry,
        bot_name=tenant.bot_name,
        org_name=tenant.name,
        system_instructions=tenant.system_instructions,
    )


# Type aliases for cleaner route signatures
DB = Annotated[AsyncSession, Depends(get_db)]
CurrentTenant = Annotated[Tenant, Depends(get_current_tenant)]
Agent = Annotated[AIAgent, Depends(get_agent)]
Memory = Annotated[RedisMemory, Depends(get_memory)]
Embed = Annotated[Embedder, Depends(get_embedder)]
