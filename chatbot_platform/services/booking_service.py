"""
services/booking_service.py
============================
Read / update bookings for the dashboard.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.schema import Booking


class BookingService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def list_bookings(self, tenant_id: str, status: str | None = None) -> list[Booking]:
        stmt = (
            select(Booking)
            .where(Booking.tenant_id == tenant_id)
            .order_by(Booking.scheduled_at.desc())
        )
        if status:
            stmt = stmt.where(Booking.status == status)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_booking(self, tenant_id: str, booking_id: str) -> Booking | None:
        booking = await self.db.get(Booking, booking_id)
        if booking and booking.tenant_id == tenant_id:
            return booking
        return None

    async def update_status(self, tenant_id: str, booking_id: str, status: str) -> Booking | None:
        booking = await self.get_booking(tenant_id, booking_id)
        if not booking:
            return None
        booking.status = status
        await self.db.flush()
        return booking
