"""add voice_mode to store_knowledge

Revision ID: c7b2e8a14d05
Revises: a4e91f3c2b10
Create Date: 2026-12-27 02:05:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c7b2e8a14d05"
down_revision: Union[str, None] = "a4e91f3c2b10"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "store_knowledge",
        sa.Column("voice_mode", sa.String(length=20), server_default="pipeline", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("store_knowledge", "voice_mode")
