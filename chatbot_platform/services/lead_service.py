"""
services/lead_service.py
========================
Read / update leads for the dashboard.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.schema import Lead


class LeadService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def list_leads(self, tenant_id: str, status: str | None = None) -> list[Lead]:
        stmt = (
            select(Lead)
            .where(Lead.tenant_id == tenant_id)
            .order_by(Lead.created_at.desc())
        )
        if status:
            stmt = stmt.where(Lead.status == status)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_lead(self, tenant_id: str, lead_id: str) -> Lead | None:
        lead = await self.db.get(Lead, lead_id)
        if lead and lead.tenant_id == tenant_id:
            return lead
        return None

    async def update_status(self, tenant_id: str, lead_id: str, status: str) -> Lead | None:
        lead = await self.get_lead(tenant_id, lead_id)
        if not lead:
            return None
        lead.status = status
        await self.db.flush()
        return lead
