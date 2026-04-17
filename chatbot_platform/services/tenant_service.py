"""
services/tenant_service.py
==========================
CRUD operations for tenants (organisations).
Passwords are hashed with bcrypt via passlib.
"""

from __future__ import annotations

import logging
import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

import uuid as _uuid_mod

import bcrypt

from db.schema import Tenant

logger = logging.getLogger(__name__)


def _slugify(name: str) -> str:
    slug = name.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_-]+", "-", slug)
    slug = slug.strip("-")
    return slug[:100]


def _hash_password(plain: str) -> str:
    # bcrypt hard limit is 72 bytes — truncate to avoid silent truncation bugs
    secret = plain.encode("utf-8")[:72]
    return bcrypt.hashpw(secret, bcrypt.gensalt()).decode("utf-8")


def _verify_password(plain: str, hashed: str) -> bool:
    secret = plain.encode("utf-8")[:72]
    return bcrypt.checkpw(secret, hashed.encode("utf-8"))


class TenantService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Create
    # ------------------------------------------------------------------

    async def create(
        self,
        name: str,
        email: str,
        password: str,
    ) -> Tenant:
        slug = _slugify(name)

        # Ensure slug uniqueness
        existing = await self._get_by_slug(slug)
        if existing:
            slug = f"{slug}-{str(existing.id)[:4]}"

        tenant = Tenant(
            name=name,
            slug=slug,
            owner_email=email,
            hashed_password=_hash_password(password),
        )
        self.db.add(tenant)
        await self.db.flush()
        logger.info("Tenant created: %s (%s)", name, slug)
        return tenant

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    async def get_by_id(self, tenant_id: str) -> Tenant | None:
        return await self.db.get(Tenant, tenant_id)

    async def get_by_email(self, email: str) -> Tenant | None:
        result = await self.db.execute(
            select(Tenant).where(Tenant.owner_email == email)
        )
        return result.scalar_one_or_none()

    async def _get_by_slug(self, slug: str) -> Tenant | None:
        result = await self.db.execute(
            select(Tenant).where(Tenant.slug == slug)
        )
        return result.scalar_one_or_none()

    # ------------------------------------------------------------------
    # Update branding
    # ------------------------------------------------------------------

    async def update_branding(
        self,
        tenant: Tenant,
        **kwargs: object,
    ) -> Tenant:
        allowed = {
            "bot_name", "bot_avatar_url", "primary_color", "secondary_color",
            "welcome_message", "placeholder_text", "system_instructions",
            "booking_email", "google_calendar_id",
        }
        for key, value in kwargs.items():
            if key in allowed:
                setattr(tenant, key, value)
        await self.db.flush()
        return tenant

    # ------------------------------------------------------------------
    # Auth
    # ------------------------------------------------------------------

    async def authenticate(self, email: str, password: str) -> Tenant | None:
        tenant = await self.get_by_email(email)
        if not tenant:
            return None
        if not _verify_password(password, tenant.hashed_password):
            return None
        return tenant
