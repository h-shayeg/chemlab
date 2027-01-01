"""Keep the caption of a file sent to the bot.

Revision ID: 0009
Revises: 0008
Create Date: 2027-01-01 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | Sequence[str] | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("files", sa.Column("caption", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("files", "caption")
