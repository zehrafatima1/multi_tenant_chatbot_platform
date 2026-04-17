"""
api/schemas.py
==============
All Pydantic request / response models for the FastAPI layer.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field, field_validator


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    email: EmailStr
    password: str = Field(..., min_length=8)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    tenant_id: str


# ---------------------------------------------------------------------------
# Tenant / Branding
# ---------------------------------------------------------------------------

class BrandingUpdate(BaseModel):
    bot_name: str | None = Field(None, max_length=100)
    primary_color: str | None = Field(None, pattern=r"^#[0-9a-fA-F]{6}$")
    secondary_color: str | None = Field(None, pattern=r"^#[0-9a-fA-F]{6}$")
    welcome_message: str | None = None
    placeholder_text: str | None = Field(None, max_length=255)
    bot_avatar_url: str | None = None
    system_instructions: str | None = None
    booking_email: EmailStr | None = None


class TenantResponse(BaseModel):
    id: str
    name: str
    slug: str
    owner_email: str
    bot_name: str
    primary_color: str
    secondary_color: str
    welcome_message: str | None
    placeholder_text: str | None
    bot_avatar_url: str | None
    system_instructions: str | None
    booking_email: str | None
    plan: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------

class ChatRequest(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=255)
    message: str = Field(..., min_length=1, max_length=4096)


class ChatResponse(BaseModel):
    session_id: str
    message: str
    tenant_id: str


class HistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatHistoryResponse(BaseModel):
    session_id: str
    messages: list[HistoryMessage]


# ---------------------------------------------------------------------------
# Ingestion
# ---------------------------------------------------------------------------

class IngestURLRequest(BaseModel):
    url: str = Field(..., description="Public URL to scrape and ingest.")

    @field_validator("url")
    @classmethod
    def must_be_http(cls, v: str) -> str:
        if not v.startswith(("http://", "https://")):
            raise ValueError("URL must start with http:// or https://")
        return v


class DocumentResponse(BaseModel):
    id: str
    source_type: str
    source_name: str
    status: str
    chunk_count: int
    error_message: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Leads
# ---------------------------------------------------------------------------

class LeadResponse(BaseModel):
    id: str
    name: str
    email: str
    phone: str | None
    message: str | None
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class LeadStatusUpdate(BaseModel):
    status: Literal["new", "contacted", "converted", "closed"]


# ---------------------------------------------------------------------------
# Bookings
# ---------------------------------------------------------------------------

class BookingResponse(BaseModel):
    id: str
    customer_name: str
    customer_email: str
    service_type: str
    scheduled_at: datetime
    notes: str | None
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class BookingStatusUpdate(BaseModel):
    status: Literal["pending", "confirmed", "cancelled"]


# ---------------------------------------------------------------------------
# Support Tickets
# ---------------------------------------------------------------------------

class TicketResponse(BaseModel):
    id: str
    customer_email: str | None
    issue_description: str
    priority: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Dashboard summary
# ---------------------------------------------------------------------------

class DashboardStats(BaseModel):
    total_documents: int
    total_leads: int
    new_leads: int
    total_bookings: int
    pending_bookings: int
    open_tickets: int
