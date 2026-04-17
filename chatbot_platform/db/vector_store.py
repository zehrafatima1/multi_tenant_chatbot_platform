"""
db/vector_store.py
==================
Semantic similarity search scoped by tenant.
All queries hit the HNSW index defined in schema.py / migration 001.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import joinedload
from sqlalchemy.ext.asyncio import AsyncSession

from db.schema import DocumentEmbedding, Document

logger = logging.getLogger(__name__)


@dataclass
class SearchResult:
    content: str
    source_type: str
    source_name: str
    chunk_index: int
    score: float          # cosine similarity (higher = more relevant)
    document_id: str


class VectorStore:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def similarity_search(
        self,
        tenant_id: str,
        query_vector: list[float],
        *,
        limit: int = 5,
        min_score: float = 0.0,
    ) -> list[SearchResult]:
        """
        Find the top-k chunks most semantically similar to query_vector
        within the given tenant's corpus.

        cosine_distance returns 0 (identical) → 2 (opposite).
        We convert to similarity = 1 - distance for callers.
        """
        distance_col = DocumentEmbedding.embedding.cosine_distance(query_vector)

        stmt = (
            select(
                DocumentEmbedding,
                distance_col.label("distance"),
            )
            .options(joinedload(DocumentEmbedding.document))
            .where(DocumentEmbedding.tenant_id == tenant_id)
            .order_by(distance_col)
            .limit(limit)
        )

        rows = (await self.session.execute(stmt)).all()

        results: list[SearchResult] = []
        for row in rows:
            doc: DocumentEmbedding = row[0]
            distance: float = row[1]
            similarity = 1.0 - distance
            if similarity < min_score:
                continue
            results.append(
                SearchResult(
                    content=doc.content,
                    source_type=doc.document.source_type if doc.document else "unknown",
                    source_name=doc.document.source_name if doc.document else "",
                    chunk_index=doc.chunk_index,
                    score=round(similarity, 4),
                    document_id=str(doc.document_id),
                )
            )

        logger.debug(
            "Vector search tenant=%s limit=%d → %d results",
            tenant_id, limit, len(results),
        )
        return results

    async def store_embeddings(
        self,
        embeddings: list[DocumentEmbedding],
    ) -> None:
        """Bulk-insert pre-constructed DocumentEmbedding ORM objects."""
        self.session.add_all(embeddings)
        # Commit is handled by the caller / pipeline
