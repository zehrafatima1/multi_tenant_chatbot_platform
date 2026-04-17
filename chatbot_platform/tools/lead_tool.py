"""
tools/lead_tool.py
==================
Captures a potential customer's contact information into the leads table.
The agent calls this when a user expresses buying intent or asks for follow-up.
"""

from __future__ import annotations

import logging
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.ext.asyncio import AsyncSession

from db.schema import Lead
from tools.base_tool import BaseTool

logger = logging.getLogger(__name__)


class LeadInput(BaseModel):
    name: str = Field(..., description="Full name of the person.", min_length=2)
    email: EmailStr = Field(..., description="Valid email address.")
    phone: str | None = Field(None, description="Optional phone number.")
    message: str = Field(
        ...,
        description="What the lead is interested in or their question.",
        min_length=5,
    )


class LeadTool(BaseTool):
    name = "lead_tool"
    description = (
        "Capture a potential customer's contact details when they express buying "
        "interest, request pricing, want a callback, or ask to be contacted. "
        "Ask for their name and email before calling this tool."
    )
    args_schema = LeadInput

    def __init__(self, db_session: AsyncSession, session_id: str | None = None) -> None:
        self.db_session = db_session
        self.session_id = session_id

    async def run(
        self,
        tenant_id: str,
        name: str,
        email: str,
        message: str,
        phone: str | None = None,
    ) -> str:
        lead = Lead(
            tenant_id=tenant_id,
            name=name,
            email=email,
            phone=phone,
            message=message,
            session_id=self.session_id,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        self.db_session.add(lead)
        # Flush so the ID is generated; commit is handled by the session context
        await self.db_session.flush()

        logger.info("Lead captured: tenant=%s email=%s", tenant_id, email)
        return (
            f"Thank you, {name}! I've saved your details and someone from our team "
            "will be in touch with you shortly at the email you provided."
        )
