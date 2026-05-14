"""
db/schema.py
============
Single source of truth for ALL database models.

Think of this file as the Prisma schema.prisma equivalent.
Every table, relationship, and index lives here.
To add a new table: define it here, then run Alembic migrations.

Migration commands (from project root):
  alembic revision --autogenerate -m "describe change"
  alembic upgrade head
  alembic downgrade -1
"""

import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
import sqlalchemy as sa
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, relationship


# ---------------------------------------------------------------------------
# Base
# ---------------------------------------------------------------------------

class Base(DeclarativeBase):
    """All models inherit from this base."""
    pass


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _uuid() -> str:
    return str(uuid.uuid4())

def _now() -> datetime:
    return datetime.utcnow()


# ---------------------------------------------------------------------------
# Tenant
# ---------------------------------------------------------------------------

class Tenant(Base):
    """
    Represents an organisation that has signed up to MUNTQ-CaaS.
    Every piece of data in the platform is scoped to a tenant_id.
    """
    __tablename__ = "tenants"

    id = sa.Column(sa.String(), primary_key=True)
    name = sa.Column(sa.String(255), nullable=False)
    slug = Column(String(100), nullable=False, unique=True, index=True)   # e.g. "acme-corp"
    owner_email = Column(String(255), nullable=False, unique=True)
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    plan = Column(String(50), nullable=False, default="free")             # free | pro | enterprise

    # Chatbot branding
    bot_name = Column(String(100), nullable=False, default="Assistant")
    bot_avatar_url = Column(Text, nullable=True)
    primary_color = Column(String(7), nullable=False, default="#6366f1")   # hex
    secondary_color = Column(String(7), nullable=False, default="#ffffff")
    welcome_message = Column(Text, nullable=True, default="Hi! How can I help you today?")
    placeholder_text = Column(String(255), nullable=True, default="Type your message...")

    # Booking configuration
    booking_email = Column(String(255), nullable=True)   # receives booking notifications
    google_calendar_id = Column(String(255), nullable=True)

    # Policy / system instructions (raw text uploaded by owner)
    system_instructions = Column(Text, nullable=True)

    # --- Custom domain email fields ---
    custom_sending_domain = sa.Column(sa.String(255), nullable=True)
    # PEM-encoded DKIM private key (sensitive)
    dkim_private_key = sa.Column(sa.Text(), nullable=True)
    # DKIM public key form (for display / verification)
    dkim_public_key = sa.Column(sa.Text(), nullable=True)
    # DKIM selector used as <selector>._domainkey.<domain>
    dkim_selector = sa.Column(sa.String(100), nullable=True)
    # Whether DNS verification passed
    domain_verified = sa.Column(sa.Boolean(), nullable=False, server_default=sa.text("false"))

    created_at = Column(DateTime, nullable=False, default=_now)
    updated_at = Column(DateTime, nullable=False, default=_now, onupdate=_now)

    # Relationships
    documents = relationship("Document", back_populates="tenant", cascade="all, delete-orphan")
    embeddings = relationship("DocumentEmbedding", back_populates="tenant", cascade="all, delete-orphan")
    leads = relationship("Lead", back_populates="tenant", cascade="all, delete-orphan")
    bookings = relationship("Booking", back_populates="tenant", cascade="all, delete-orphan")
    support_tickets = relationship("SupportTicket", back_populates="tenant", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Tenant {self.slug}>"


# ---------------------------------------------------------------------------
# Document (source metadata)
# ---------------------------------------------------------------------------

class Document(Base):
    """
    Metadata record for an ingested source (website URL or PDF file).
    The actual vector chunks are stored in DocumentEmbedding.
    """
    __tablename__ = "documents"

    id = Column(String(36), primary_key=True, default=_uuid)
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    source_type = Column(String(20), nullable=False)   # 'website' | 'pdf' | 'policy'
    source_name = Column(String(500), nullable=False)  # URL or filename
    status = Column(String(20), nullable=False, default="pending")  # pending | processing | ready | failed
    error_message = Column(Text, nullable=True)
    chunk_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, nullable=False, default=_now)
    updated_at = Column(DateTime, nullable=False, default=_now, onupdate=_now)

    # Relationships
    tenant = relationship("Tenant", back_populates="documents")
    embeddings = relationship("DocumentEmbedding", back_populates="document", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("tenant_id", "source_name", name="uq_tenant_source"),
    )

    def __repr__(self) -> str:
        return f"<Document {self.source_type}:{self.source_name}>"


# ---------------------------------------------------------------------------
# DocumentEmbedding (vector chunks)
# ---------------------------------------------------------------------------

class DocumentEmbedding(Base):
    """
    A single text chunk with its vector embedding.
    All semantic search queries hit this table.
    """
    __tablename__ = "document_embeddings"

    id = Column(String(36), primary_key=True, default=_uuid)
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False)
    document_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)

    content = Column(Text, nullable=False)
    # 1024-dim for most open-source models (BGE-M3, Nomic, etc.)
    # Change EMBEDDING_DIM in settings.py to match your model.
    embedding = Column(Vector(768), nullable=False)
    chunk_index = Column(Integer, nullable=False, default=0)
    metadata_ = Column("metadata", JSONB, nullable=False, default=dict)

    created_at = Column(DateTime, nullable=False, default=_now)

    # Relationships
    tenant = relationship("Tenant", back_populates="embeddings")
    document = relationship("Document", back_populates="embeddings")

    __table_args__ = (
        # HNSW index for fast approximate nearest-neighbour search (pgvector >= 0.5)
        Index(
            "ix_embeddings_tenant_hnsw",
            "tenant_id",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    def __repr__(self) -> str:
        return f"<Embedding doc={self.document_id} chunk={self.chunk_index}>"


# ---------------------------------------------------------------------------
# Lead
# ---------------------------------------------------------------------------

class Lead(Base):
    """
    Captured contact information from a chatbot conversation.
    """
    __tablename__ = "leads"

    id = Column(String(36), primary_key=True, default=_uuid)
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)

    name = Column(String(255), nullable=False)
    email = Column(String(255), nullable=False)
    phone = Column(String(50), nullable=True)
    message = Column(Text, nullable=True)
    session_id = Column(String(255), nullable=True)  # links back to chat session
    status = Column(String(30), nullable=False, default="new")  # new | contacted | converted | closed
    extra_data = Column(JSONB, nullable=False, default=dict)

    created_at = Column(DateTime, nullable=False, default=_now)
    updated_at = Column(DateTime, nullable=False, default=_now, onupdate=_now)

    # Relationships
    tenant = relationship("Tenant", back_populates="leads")

    def __repr__(self) -> str:
        return f"<Lead {self.email}>"


# ---------------------------------------------------------------------------
# Booking
# ---------------------------------------------------------------------------

class Booking(Base):
    """
    An appointment booked through the chatbot.
    """
    __tablename__ = "bookings"

    id = Column(String(36), primary_key=True, default=_uuid)
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)

    customer_name = Column(String(255), nullable=False)
    customer_email = Column(String(255), nullable=False)
    service_type = Column(String(255), nullable=False)
    scheduled_at = Column(DateTime, nullable=False)
    notes = Column(Text, nullable=True)
    status = Column(String(30), nullable=False, default="pending")  # pending | confirmed | cancelled
    calendar_event_id = Column(String(255), nullable=True)  # Google Calendar event ID
    session_id = Column(String(255), nullable=True)

    created_at = Column(DateTime, nullable=False, default=_now)
    updated_at = Column(DateTime, nullable=False, default=_now, onupdate=_now)

    # Relationships
    tenant = relationship("Tenant", back_populates="bookings")

    def __repr__(self) -> str:
        return f"<Booking {self.customer_email} @ {self.scheduled_at}>"


# ---------------------------------------------------------------------------
# SupportTicket
# ---------------------------------------------------------------------------

class SupportTicket(Base):
    """
    A support request raised via the chatbot when the agent cannot resolve a query.
    """
    __tablename__ = "support_tickets"

    id = Column(String(36), primary_key=True, default=_uuid)
    tenant_id = Column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)

    customer_email = Column(String(255), nullable=True)
    issue_description = Column(Text, nullable=False)
    priority = Column(String(20), nullable=False, default="medium")  # low | medium | high | urgent
    status = Column(String(30), nullable=False, default="open")      # open | in_progress | resolved | closed
    session_id = Column(String(255), nullable=True)
    resolution_notes = Column(Text, nullable=True)

    created_at = Column(DateTime, nullable=False, default=_now)
    updated_at = Column(DateTime, nullable=False, default=_now, onupdate=_now)

    # Relationships
    tenant = relationship("Tenant", back_populates="support_tickets")

    def __repr__(self) -> str:
        return f"<Ticket {self.id} [{self.status}]>"


# ---------------------------------------------------------------------------
# NOTE: To add a new table in the future:
#   1. Define it here (inherit from Base)
#   2. Add relationship() references in Tenant if tenant-scoped
#   3. Run: alembic revision --autogenerate -m "add <table>"
#   4. Run: alembic upgrade head
# ---------------------------------------------------------------------------
