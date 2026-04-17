"""
tools/suggestion_tool.py
=========================
Returns context-aware product or service suggestions by searching
the knowledge base for related content.
Falls back to a generic helpful response if nothing is found.
"""

from __future__ import annotations

import logging

from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from db.vector_store import VectorStore
from ingestion.embedder import Embedder
from tools.base_tool import BaseTool

logger = logging.getLogger(__name__)


class SuggestionInput(BaseModel):
    current_interest: str = Field(
        ...,
        description="The product, service, or topic the user is currently asking about.",
        min_length=3,
    )


class SuggestionTool(BaseTool):
    name = "suggestion_tool"
    description = (
        "Suggest related products, services, or resources based on what the user "
        "is currently interested in. Use this to up-sell or cross-sell naturally."
    )
    args_schema = SuggestionInput

    def __init__(self, db_session: AsyncSession, embedder: Embedder | None = None) -> None:
        self.vector_store = VectorStore(db_session)
        self.embedder = embedder

    async def run(self, tenant_id: str, current_interest: str) -> str:
        # If embedder is available, do semantic lookup in knowledge base
        if self.embedder:
            try:
                query_vector = await self.embedder.embed(
                    f"products and services related to {current_interest}"
                )
                results = await self.vector_store.similarity_search(
                    tenant_id=tenant_id,
                    query_vector=query_vector,
                    limit=3,
                    min_score=0.4,
                )
                if results:
                    suggestions = "\n".join(
                        f"- {r.content[:120].strip()}…" for r in results
                    )
                    return (
                        f"Based on your interest in **{current_interest}**, "
                        f"here are some related options you might find helpful:\n\n"
                        f"{suggestions}"
                    )
            except Exception as exc:
                logger.warning("Suggestion vector search failed: %s", exc)

        # Graceful fallback
        return (
            f"I'd love to suggest some options related to {current_interest}. "
            "Could you tell me a bit more about what you're looking for so I can "
            "point you in the right direction?"
        )
