"""
services/tenant_service.py
==========================
CRUD operations for tenants (organisations).
Passwords are hashed with bcrypt via passlib.
"""

from __future__ import annotations

import base64
import logging
import re
import uuid
from typing import Optional, Tuple

import bcrypt

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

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

    # ------------------------------------------------------------------
    # DKIM
    # ------------------------------------------------------------------

    async def generate_dkim_keys(db: AsyncSession, tenant_id: str) -> Tuple[str, str, str]:
        """
        Generate 2048-bit RSA keypair for DKIM for the given tenant.
        Stores dkim_private_key (PEM), dkim_public_key (PEM) and selector on the tenant record.
        Returns (selector, dkim_dns_host, dkim_dns_value) where dkim_dns_host is the TXT host
        clients should add and dkim_dns_value is the TXT value (v=DKIM1; k=rsa; p=BASE64PUB).
        """
        # Generate RSA keypair
        private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        priv_pem = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ).decode("utf-8")

        public_key = private_key.public_key()
        pub_pem = public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        ).decode("utf-8")

        # Extract base64 public key body without PEM headers for DNS value
        pub_lines = pub_pem.splitlines()
        pub_body = "".join(pub_lines[1:-1])  # drop -----BEGIN/END lines
        selector = f"m{uuid.uuid4().hex[:8]}"  # random short selector

        # Store on tenant
        stmt = update(Tenant).where(Tenant.id == tenant_id).values(
            dkim_private_key=priv_pem,
            dkim_public_key=pub_pem,
            dkim_selector=selector,
            domain_verified=False
        ).execution_options(synchronize_session="fetch")
        await db.execute(stmt)
        await db.commit()

        # DNS host and value
        dkim_host = f"{selector}._domainkey"
        dkim_value = f"v=DKIM1; k=rsa; p={pub_body}"
        return selector, dkim_host, dkim_value