"""
ingestion/pipeline.py
=====================
Orchestrates the full document ingestion pipeline:
  load → clean → chunk → embed (batched) → store

Each call to run() is atomic: all chunks for all sources are committed
together or rolled back on failure.
"""

from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from db.schema import Document, DocumentEmbedding
from ingestion.chunker import Chunker
from ingestion.cleaner import Cleaner
from ingestion.embedder import Embedder
from ingestion.sources.base_source import BaseSource

logger = logging.getLogger(__name__)


class IngestionPipeline:
    def __init__(self, db_session: AsyncSession, embedder: Embedder) -> None:
        self.session = db_session
        self.embedder = embedder
        self.cleaner = Cleaner()
        self.chunker = Chunker()

    async def run(
        self,
        tenant_id: str,
        sources: list[BaseSource],
        document_records: list[Document],
    ) -> int:
        """
        Ingest one or more sources for a tenant.

        Args:
            tenant_id:        Tenant scope.
            sources:          Source objects (website / pdf / policy).
            document_records: Pre-created Document ORM rows (one per source).
                              They must already be flushed to the session so
                              their IDs are available.

        Returns:
            Total number of embedding chunks stored.
        """
        total_chunks = 0

        for source, doc_record in zip(sources, document_records):
            try:
                doc_record.status = "processing"
                doc_record.updated_at = datetime.utcnow()
                await self.session.flush()

                # 1. Load raw content
                raw_items = await source.load()

                # 2. Clean + chunk all items, collect texts
                all_texts: list[str] = []
                all_indices: list[int] = []

                for item in raw_items:
                    cleaned = self.cleaner.clean(item.text)
                    chunks = self.chunker.split(cleaned)
                    for idx, chunk in enumerate(chunks):
                        all_texts.append(chunk)
                        all_indices.append(idx)

                if not all_texts:
                    logger.warning("Source %s produced no text.", source)
                    doc_record.status = "failed"
                    doc_record.error_message = "No extractable text found."
                    continue

                # 3. Batch-embed all chunks (one HTTP round-trip per batch)
                vectors = await self.embedder.embed_batch(all_texts)

                # 4. Build ORM objects
                embedding_objs = [
                    DocumentEmbedding(
                        tenant_id=tenant_id,
                        document_id=doc_record.id,
                        content=text,
                        embedding=vector,
                        chunk_index=idx,
                    )
                    for text, vector, idx in zip(all_texts, vectors, all_indices)
                ]

                self.session.add_all(embedding_objs)

                doc_record.chunk_count = len(embedding_objs)
                doc_record.status = "ready"
                doc_record.updated_at = datetime.utcnow()
                total_chunks += len(embedding_objs)

                logger.info(
                    "Ingested source=%s chunks=%d tenant=%s",
                    doc_record.source_name,
                    len(embedding_objs),
                    tenant_id,
                )

            except Exception as exc:
                logger.exception("Ingestion failed for %s", doc_record.source_name)
                doc_record.status = "failed"
                doc_record.error_message = str(exc)
                doc_record.updated_at = datetime.utcnow()

        # Single commit for all sources
        await self.session.commit()
        return total_chunks
