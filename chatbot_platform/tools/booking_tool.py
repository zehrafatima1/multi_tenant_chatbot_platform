"""
tools/booking_tool.py
=====================
Creates a booking record in the database and optionally sends a
confirmation email. Google Calendar integration can be added here.
"""

from __future__ import annotations

import logging
import uuid
import asyncio
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from db.schema import Booking, Tenant
from tools.base_tool import BaseTool
from services.email_service import EmailService

logger = logging.getLogger(__name__)


class BookingInput(BaseModel):
    customer_name: str = Field(..., description="Full name of the person booking.", min_length=2)
    customer_email: EmailStr = Field(..., description="Email address for booking confirmation.")
    service_type: str = Field(
        ...,
        description="Type of service or meeting being booked (e.g. 'demo', 'consultation').",
    )
    scheduled_at: str = Field(
        ...,
        description="Requested date and time in ISO 8601 format (e.g. '2024-12-15T14:00:00').",
    )
    notes: str | None = Field(None, description="Any additional notes or requirements.")


class BookingTool(BaseTool):
    name = "booking_tool"
    description = (
        "Schedule an appointment or meeting for a user. Before calling this, "
        "collect their name, email, preferred date/time, and the type of service "
        "they need. Confirm all details with the user first."
    )
    args_schema = BookingInput

    def __init__(self, db_session: AsyncSession, session_id: str | None = None) -> None:
        self.db_session = db_session
        self.session_id = session_id

    async def run(
        self,
        tenant_id: str,
        customer_name: str,
        customer_email: str,
        service_type: str,
        scheduled_at: str,
        notes: str | None = None,
    ) -> str:
        try:
            scheduled_dt = datetime.fromisoformat(scheduled_at)
        except ValueError:
            return (
                "I couldn't parse that date/time format. "
                "Please provide it in ISO 8601 format, e.g. '2024-12-15T14:00:00'."
            )

        # Check for existing booking at this exact time
        stmt = select(Booking).where(
            Booking.tenant_id == tenant_id,
            Booking.scheduled_at == scheduled_dt,
            Booking.status.in_(["pending", "confirmed"])
        )
        existing_booking = await self.db_session.execute(stmt)
        if existing_booking.scalars().first():
            return (
                f"The time slot at {scheduled_at} is already booked. "
                "Please apologize to the user and ask them to choose another date or time."
            )

        booking = Booking(
            tenant_id=tenant_id,
            customer_name=customer_name,
            customer_email=customer_email,
            service_type=service_type,
            scheduled_at=scheduled_dt,
            notes=notes,
            session_id=self.session_id,
            status="pending",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        self.db_session.add(booking)
        await self.db_session.flush()

        # Get tenant info for email
        tenant = await self.db_session.get(Tenant, tenant_id)
        tenant_name = tenant.name if tenant else "MUNTQ Platform"
        reply_to = tenant.booking_email if tenant else None

        ref = str(booking.id)[:8].upper()
        formatted_dt = scheduled_dt.strftime('%B %d, %Y at %I:%M %p')
        
        # Fire off the email in the background to not hold up the AI agent's response
        email_svc = EmailService()
        asyncio.create_task(
            email_svc.send_booking_confirmation(
                customer_name=customer_name,
                customer_email=customer_email,
                service_type=service_type,
                scheduled_dt=formatted_dt,
                reference=ref,
                tenant_name=tenant_name,
                scheduled_datetime=scheduled_dt,
                reply_to=reply_to
            )
        )

        logger.info(
            "Booking created: tenant=%s email=%s service=%s at=%s ref=%s",
            tenant_id, customer_email, service_type, scheduled_at, ref,
        )

        return (
            f"Your {service_type} has been booked for "
            f"{formatted_dt}. "
            f"A confirmation will be sent to {customer_email}. "
            f"Reference: #{ref}"
        )
