"""enable pgvector

Revision ID: 66672f358c15
Revises: d783a27e5e40
Create Date: 2026-06-12 15:25:57.030003

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '66672f358c15'
down_revision: Union[str, Sequence[str], None] = 'd783a27e5e40'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")


def downgrade() -> None:
    pass  # extension shared; never drop
