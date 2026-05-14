"""Add tenant custom domain & dkim fields

Revision ID: 003
Revises: 002
Create Date: 2026-05-12 00:00:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "003"
down_revision: Union[str, Sequence[str], None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("tenants", sa.Column("custom_sending_domain", sa.String(255), nullable=True))
    op.add_column("tenants", sa.Column("dkim_private_key", sa.Text(), nullable=True))
    op.add_column("tenants", sa.Column("dkim_public_key", sa.Text(), nullable=True))
    op.add_column("tenants", sa.Column("dkim_selector", sa.String(100), nullable=True))
    op.add_column("tenants", sa.Column("domain_verified", sa.Boolean(), nullable=False, server_default=sa.text("false")))


def downgrade() -> None:
    op.drop_column("tenants", "domain_verified")
    op.drop_column("tenants", "dkim_selector")
    op.drop_column("tenants", "dkim_public_key")
    op.drop_column("tenants", "dkim_private_key")
    op.drop_column("tenants", "custom_sending_domain")