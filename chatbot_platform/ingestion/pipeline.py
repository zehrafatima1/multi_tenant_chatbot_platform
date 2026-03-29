from typing import List
from sqlalchemy.ext.asyncio import AsyncSession
from db.models import DocumentEmbedding
from ingestion.sources.base_source import BaseSource
from ingestion.cleaner import Cleaner
from ingestion.chunker import Chunker
from ingestion.embedder import Embedder

class IngestionPipeline:
    def __init__(self, db_session: AsyncSession, embedder: Embedder):
        self.db_session = db_session
        self.embedder = embedder
        self.cleaner = Cleaner()
        self.chunker = Chunker()

    async def run(self, tenant_id: str, sources: List[BaseSource]):
        all_embeddings = []

        for source in sources:
            # 1. Load
            raw_data = await source.load() # List of dicts
            
            for item in raw_data:
                # 2. Clean
                cleaned_text = self.cleaner.clean(item['text'])
                
                # 3. Chunk
                chunks = self.chunker.split(cleaned_text)
                
                # 4. Embed & Batch
                for chunk in chunks:
                    vector = await self.embedder.get_embedding(chunk)
                    
                    doc_obj = DocumentEmbedding(
                        tenant_id=tenant_id,
                        content=chunk,
                        embedding=vector,
                        source_type=item['source_type'],
                        source_name=item['source_name']
                    )
                    all_embeddings.append(doc_obj)

        # 5. Atomic Store
        if all_embeddings:
            self.db_session.add_all(all_embeddings)
            await self.db_session.commit()
            
        return len(all_embeddings)