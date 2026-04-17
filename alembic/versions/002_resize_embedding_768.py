"""Resize embedding vector from 1024 to 768 dimensions

Revision ID: 002
Revises: 001
Create Date: 2026-04-17 00:00:00.000000
"""
from typing import Sequence, Union

from alembic import op

revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Drop old HNSW index first (can't ALTER a column with an index on it)
    op.execute("DROP INDEX IF EXISTS ix_embeddings_tenant_hnsw")

    # Truncate embeddings — existing 1024-dim vectors are incompatible with 768-dim
    op.execute("TRUNCATE TABLE document_embeddings")

    # Alter the column type
    op.execute("ALTER TABLE document_embeddings ALTER COLUMN embedding TYPE vector(768)")

    # Recreate HNSW index with correct dimension
    op.execute("""
        CREATE INDEX ix_embeddings_tenant_hnsw
        ON document_embeddings
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_embeddings_tenant_hnsw")
    op.execute("TRUNCATE TABLE document_embeddings")
    op.execute("ALTER TABLE document_embeddings ALTER COLUMN embedding TYPE vector(1024)")
    op.execute("""
        CREATE INDEX ix_embeddings_tenant_hnsw
        ON document_embeddings
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
    """)
