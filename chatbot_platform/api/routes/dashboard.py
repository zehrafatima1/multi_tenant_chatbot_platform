"""
api/routes/dashboard.py
========================
Dashboard data — stats, leads, bookings, support tickets.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from api.deps import CurrentTenant, DB
from api.schemas import (
    BookingResponse,
    BookingStatusUpdate,
    DashboardStats,
    LeadResponse,
    LeadStatusUpdate,
    TicketResponse,
)
from db.schema import Document, Lead, Booking, SupportTicket
from services.booking_service import BookingService
from services.lead_service import LeadService
from sqlalchemy import func, select

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/stats", response_model=DashboardStats)
async def get_stats(tenant: CurrentTenant, db: DB):
    tid = str(tenant.id)

    async def _count(model, **filters):
        stmt = select(func.count()).select_from(model).where(model.tenant_id == tid)
        for col, val in filters.items():
            stmt = stmt.where(getattr(model, col) == val)
        return (await db.execute(stmt)).scalar_one()

    return DashboardStats(
        total_documents=await _count(Document),
        total_leads=await _count(Lead),
        new_leads=await _count(Lead, status="new"),
        total_bookings=await _count(Booking),
        pending_bookings=await _count(Booking, status="pending"),
        open_tickets=await _count(SupportTicket, status="open"),
    )


# ---------------------------------------------------------------------------
# Leads
# ---------------------------------------------------------------------------

@router.get("/leads", response_model=list[LeadResponse])
async def list_leads(tenant: CurrentTenant, db: DB, status: str | None = None):
    svc = LeadService(db)
    leads = await svc.list_leads(str(tenant.id), status=status)
    return [LeadResponse.model_validate(l) for l in leads]


@router.patch("/leads/{lead_id}", response_model=LeadResponse)
async def update_lead(
    lead_id: str,
    body: LeadStatusUpdate,
    tenant: CurrentTenant,
    db: DB,
):
    svc = LeadService(db)
    lead = await svc.update_status(str(tenant.id), lead_id, body.status)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    return LeadResponse.model_validate(lead)


# ---------------------------------------------------------------------------
# Bookings
# ---------------------------------------------------------------------------

@router.get("/bookings", response_model=list[BookingResponse])
async def list_bookings(tenant: CurrentTenant, db: DB, status: str | None = None):
    svc = BookingService(db)
    bookings = await svc.list_bookings(str(tenant.id), status=status)
    return [BookingResponse.model_validate(b) for b in bookings]


@router.patch("/bookings/{booking_id}", response_model=BookingResponse)
async def update_booking(
    booking_id: str,
    body: BookingStatusUpdate,
    tenant: CurrentTenant,
    db: DB,
):
    svc = BookingService(db)
    booking = await svc.update_status(str(tenant.id), booking_id, body.status)
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found.")
    return BookingResponse.model_validate(booking)


# ---------------------------------------------------------------------------
# Support Tickets
# ---------------------------------------------------------------------------

@router.get("/tickets", response_model=list[TicketResponse])
async def list_tickets(tenant: CurrentTenant, db: DB, status: str | None = None):
    from sqlalchemy import select
    stmt = select(SupportTicket).where(SupportTicket.tenant_id == str(tenant.id))
    if status:
        stmt = stmt.where(SupportTicket.status == status)
    stmt = stmt.order_by(SupportTicket.created_at.desc())
    result = await db.execute(stmt)
    tickets = result.scalars().all()
    return [TicketResponse.model_validate(t) for t in tickets]
