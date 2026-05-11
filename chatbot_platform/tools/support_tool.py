"""
tools/support_tool.py
=====================
Creates a support ticket in the database when the agent cannot resolve
a user's issue or the user explicitly requests human assistance.
"""

from __future__ import annotations

import logging
import asyncio
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.ext.asyncio import AsyncSession

from db.schema import SupportTicket, Tenant
from tools.base_tool import BaseTool
from services.email_service import EmailService

logger = logging.getLogger(__name__)

Priority = Literal["low", "medium", "high", "urgent"]


class SupportInput(BaseModel):
    issue_description: str = Field(
        ...,
        description="Detailed description of the user's problem.",
        min_length=10,
    )
    priority: Priority = Field(
        default="medium",
        description="Ticket priority: low | medium | high | urgent.",
    )
    customer_email: EmailStr = Field(
        ...,
        description="Customer's email address.",
    )


class SupportTool(BaseTool):
    name = "support_tool"
    description = (
        "Create a support ticket when you cannot resolve a user's issue, "
        "when they ask to speak with a human, or when the issue requires "
        "manual intervention. Collect as much detail as possible first."
    )
    args_schema = SupportInput

    def __init__(self, db_session: AsyncSession, session_id: str | None = None) -> None:
        self.db_session = db_session
        self.session_id = session_id

    async def run(
        self,
        tenant_id: str,
        issue_description: str,
        customer_email: str,
        priority: str = "medium",
    ) -> str:
        ticket = SupportTicket(
            tenant_id=tenant_id,
            issue_description=issue_description,
            priority=priority,
            customer_email=customer_email,
            session_id=self.session_id,
            status="open",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        self.db_session.add(ticket)
        await self.db_session.flush()

        # Get tenant info for email
        tenant = await self.db_session.get(Tenant, tenant_id)
        tenant_name = tenant.name if tenant else "MUNTQ Platform"
        reply_to = tenant.owner_email if tenant else None

        ref = str(ticket.id)[:8].upper()
        
        # Dispatch background email
        email_svc = EmailService()
        asyncio.create_task(
            email_svc.send_support_ticket_confirmation(
                customer_email=customer_email,
                issue_description=issue_description,
                priority=priority,
                reference=ref,
                tenant_name=tenant_name,
                reply_to=reply_to
            )
        )
        logger.info(
            "Support ticket created: tenant=%s ref=%s priority=%s",
            tenant_id, ref, priority,
        )

        return (
            f"I've raised a support ticket (#{ref}) with {priority} priority. "
            "A member of our team will review it and get back to you as soon as possible. "
            + (f"We'll reach you at {customer_email}." if customer_email else "")
        )
