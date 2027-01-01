"""Thumbnails and the cleanup of stored files.

Revision ID: 0010
Revises: 0009
Create Date: 2027-01-01 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | Sequence[str] | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("files", sa.Column("thumbnail_key", sa.Text(), nullable=True))
    op.add_column("files", sa.Column("purged_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index(
        "ix_files_unpurged",
        "files",
        ["deleted_at"],
        postgresql_where=sa.text("status = 'deleted' AND purged_at IS NULL"),
    )
    op.create_index(
        "ix_files_unprocessed",
        "files",
        ["confirmed_at"],
        postgresql_where=sa.text("status = 'ready' AND sha256 IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_files_unprocessed", "files")
    op.drop_index("ix_files_unpurged", "files")
    op.drop_column("files", "purged_at")
    op.drop_column("files", "thumbnail_key")
