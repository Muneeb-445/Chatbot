"""Add keyword search and reference marks to document chunks

Revision ID: 20261227_003
Revises: 20261226_002
Create Date: 2026-12-27
"""

from typing import Sequence, Union

from alembic import op
from sqlalchemy.dialects.postgresql import TSVECTOR
import sqlalchemy as sa


revision: str = "20261227_003"
down_revision: Union[str, None] = "20261226_002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Existing chunks count as normal text until scripts.reprocess_documents has run
    op.add_column(
        "document_chunks",
        sa.Column("is_reference", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    # PostgreSQL fills this column itself, also for existing chunks
    op.add_column(
        "document_chunks",
        sa.Column(
            "search_vector",
            TSVECTOR(),
            sa.Computed("to_tsvector('english', text)", persisted=True),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("document_chunks", "search_vector")
    op.drop_column("document_chunks", "is_reference")
