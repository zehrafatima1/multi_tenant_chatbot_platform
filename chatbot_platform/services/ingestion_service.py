"""
services/ingestion_service.py
==============================
Coordinates document ingestion end-to-end:
  - Creates or resets Document records in the DB
  - Builds source objects
  - Delegates to IngestionPipeline

Re-ingesting an existing URL/filename is supported: the old document record
and all its embeddings are deleted first (CASCADE), then re-created fresh.
"""

from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.schema import Document
from ingestion.embedder import Embedder
from ingestion.pipeline import IngestionPipeline
from ingestion.sources.pdf_source import PDFSource
from ingestion.sources.website_source import WebsiteSource

logger = logging.getLogger(__name__)


class IngestionService:
    def __init__(self, db: AsyncSession, embedder: Embedder) -> None:
        self.db = db
        self.embedder = embedder
        self.pipeline = IngestionPipeline(db_session=db, embedder=embedder)

    async def _get_or_create_doc(
        self,
        tenant_id: str,
        source_type: str,
        source_name: str,
    ) -> Document:
        """
        Return existing document (resetting it to pending) or create a new one.
        Deletes old embeddings via CASCADE when resetting.
        """
        result = await self.db.execute(
            select(Document).where(
                Document.tenant_id == tenant_id,
                Document.source_name == source_name,
            )
        )
        existing = result.scalar_one_or_none()

        now = datetime.utcnow()

        if existing:
            # Reset so the pipeline re-processes it cleanly
            # Old DocumentEmbedding rows are deleted via ON DELETE CASCADE
            await self.db.delete(existing)
            await self.db.flush()

        doc = Document(
            tenant_id=tenant_id,
            source_type=source_type,
            source_name=source_name,
            status="pending",
            created_at=now,
            updated_at=now,
        )
        self.db.add(doc)
        await self.db.flush()
        return doc

    async def ingest_url(self, tenant_id: str, url: str) -> Document:
        doc = await self._get_or_create_doc(tenant_id, "website", url)
        source = WebsiteSource(url=url)
        await self.pipeline.run(
            tenant_id=tenant_id,
            sources=[source],
            document_records=[doc],
        )
        return doc

    async def ingest_pdf(
        self,
        tenant_id: str,
        file_bytes: bytes,
        filename: str,
        source_type: str = "pdf",
    ) -> Document:
        doc = await self._get_or_create_doc(tenant_id, source_type, filename)
        source = PDFSource(file_bytes=file_bytes, filename=filename, source_type=source_type)
        await self.pipeline.run(
            tenant_id=tenant_id,
            sources=[source],
            document_records=[doc],
        )
        return doc

    async def get_documents(self, tenant_id: str) -> list[Document]:
        result = await self.db.execute(
            select(Document)
            .where(Document.tenant_id == tenant_id)
            .order_by(Document.created_at.desc())
        )
        return list(result.scalars().all())

    async def delete_document(self, tenant_id: str, document_id: str) -> bool:
        doc = await self.db.get(Document, document_id)
        if not doc or doc.tenant_id != tenant_id:
            return False
        await self.db.delete(doc)
        await self.db.flush()
        return True
