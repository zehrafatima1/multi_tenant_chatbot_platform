"""
tools/qna_tool.py
=================
Retrieval-Augmented Generation (RAG) question-answering tool.
Embeds the user's query, runs a vector similarity search against
the tenant's knowledge base, and returns the top-k context chunks
for the agent to synthesise an answer from.
"""

from __future__ import annotations

import logging

from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from db.vector_store import VectorStore
from ingestion.embedder import Embedder
from tools.base_tool import BaseTool

logger = logging.getLogger(__name__)


class QnAInput(BaseModel):
    query: str = Field(
        ...,
        description="The specific question to look up in the knowledge base.",
        min_length=3,
    )
    limit: int = Field(
        default=5,
        description="Number of context chunks to retrieve (1-10).",
        ge=1,
        le=10,
    )


class QnATool(BaseTool):
    name = "qna_tool"
    description = (
        "Search the company's knowledge base — including uploaded websites, "
        "PDFs, and policy documents — to answer questions about products, "
        "services, policies, pricing, or any factual information."
    )
    args_schema = QnAInput

    def __init__(self, db_session: AsyncSession, embedder: Embedder) -> None:
        self.vector_store = VectorStore(db_session)
        self.embedder = embedder

    async def run(self, tenant_id: str, query: str, limit: int = 5) -> str:
        query_vector = await self.embedder.embed(query)

        results = await self.vector_store.similarity_search(
            tenant_id=tenant_id,
            query_vector=query_vector,
            limit=limit,
            min_score=0.3,   # ignore very low similarity results
        )

        if not results:
            return (
                "I searched the knowledge base but couldn't find relevant information "
                "for that question. Please rephrase or ask something else."
            )

        parts: list[str] = []
        for r in results:
            label = f"[{r.source_type.upper()}: {r.source_name}] (score: {r.score})"
            parts.append(f"{label}\n{r.content}")

        return "\n\n---\n\n".join(parts)
