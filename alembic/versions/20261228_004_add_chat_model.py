"""Add the chosen chat model to users

Revision ID: 20261228_004
Revises: 20261227_003
Create Date: 2026-12-28
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261228_004"
down_revision: Union[str, None] = "20261227_003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("chat_model", sa.String(length=100), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "chat_model")
