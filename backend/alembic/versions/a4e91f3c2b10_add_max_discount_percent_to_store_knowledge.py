"""add max_discount_percent to store_knowledge

Revision ID: a4e91f3c2b10
Revises: d86ca246aa38
Create Date: 2026-12-25 23:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a4e91f3c2b10'
down_revision: Union[str, None] = 'd86ca246aa38'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'store_knowledge',
        sa.Column('max_discount_percent', sa.Integer(), server_default='0', nullable=False),
    )


def downgrade() -> None:
    op.drop_column('store_knowledge', 'max_discount_percent')
