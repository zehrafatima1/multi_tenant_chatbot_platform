from sqlalchemy import Column, String, JSON, Integer, UUID, ForeignKey, Text
from sqlalchemy.orm import declarative_base
from pgvector.sqlalchemy import Vector
import uuid

Base = declarative_base()

class DocumentEmbedding(Base):
    __tablename__ = "document_embeddings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(String, index=True, nullable=False)
    content = Column(Text, nullable=False)
    # Using 1536 for OpenAI or 1024/768 for typical open-source models (e.g., Mistral/BGE)
    embedding = Column(Vector(1024)) 
    source_type = Column(String)  # 'website' or 'pdf'
    source_name = Column(String)  # 'https://example.com' or 'manual.pdf'
    metadata = Column(JSON, default={})