import os
from typing import List
from pydantic import BaseModel, Field
from tools.base_tool import BaseTool
from db.vector_store import VectorStore
from sqlalchemy.ext.asyncio import AsyncSession

# In a real app, you'd use a proper embedding library/service
# For this implementation, we assume an 'Embedder' service exists
from ingestion.embedder import Embedder 

class QnASchema(BaseModel):
    query: str = Field(..., description="The specific question to look up in the knowledge base.")

class QnATool(BaseTool):
    name = "qna_tool"
    description = (
        "Search the company's knowledge base (websites and uploaded PDFs) "
        "to answer specific questions about products, policies, or info."
    )
    args_schema = QnASchema

    def __init__(self, db_session: AsyncSession, embedder: Embedder):
        self.vector_store = VectorStore(db_session)
        self.embedder = embedder

    async def run(self, tenant_id: str, input: dict) -> dict:
        try:
            # 1. Extract query
            query = input.get("query", "")

            # 2. Generate embedding
            query_vector = await self.embedder.get_embedding(query)

            # 3. Search vector DB
            results = await self.vector_store.similarity_search(
                tenant_id=tenant_id,
                query_vector=query_vector,
                limit=4
            )

            if not results:
                return {
                    "status": "success",
                    "content": "No relevant information found in the knowledge base."
                }

            # 4. Format context
            context_chunks = []
            for res in results:
                source_info = f"[{res.source_type.upper()}: {res.source_name}]"
                context_chunks.append(f"{source_info}\n{res.content}")

            formatted_context = "\n\n---\n\n".join(context_chunks)

            # 5. Return (TEMP: no LLM yet)
            return {
                "status": "success",
                "content": formatted_context
            }

        except Exception as e:
            return {
                "status": "error",
                "content": str(e)
            }