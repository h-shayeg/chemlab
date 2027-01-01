"""Chart previews of instrument files.

Revision ID: 0013
Revises: 0012
Create Date: 2027-01-01 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0013"
down_revision: str | Sequence[str] | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("files", sa.Column("preview", postgresql.JSONB(), nullable=True))
    op.add_column(
        "files",
        sa.Column("preview_tries", sa.SmallInteger(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_column("files", "preview_tries")
    op.drop_column("files", "preview")
