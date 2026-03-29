from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from db.models import DocumentEmbedding

class VectorStore:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def similarity_search(self, tenant_id: str, query_vector: list, limit: int = 5):
        """
        Executes a vector similarity search scoped to a specific tenant.
        The <=> operator in pgvector represents cosine distance.
        """
        # We order by distance (ascending) to get the most similar results
        query = (
            select(DocumentEmbedding)
            .filter(DocumentEmbedding.tenant_id == tenant_id)
            .order_by(DocumentEmbedding.embedding.cosine_distance(query_vector))
            .limit(limit)
        )
        
        result = await self.session.execute(query)
        return result.scalars().all()