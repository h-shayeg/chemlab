"""Add files.

Revision ID: 0008
Revises: 0007
Create Date: 2027-01-01 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | Sequence[str] | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "files",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("sample_id", sa.Uuid(), nullable=True),
        sa.Column("test_run_id", sa.Uuid(), nullable=True),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("storage_key", sa.Text(), nullable=False),
        sa.Column("original_name", sa.Text(), nullable=False),
        sa.Column("mime_type", sa.Text(), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), server_default="pending", nullable=False),
        sa.Column("uploaded_by", sa.Uuid(), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_files"),
        sa.UniqueConstraint("storage_key", name="uq_files_storage_key"),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_files_workspace_id_workspaces",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "sample_id"],
            ["samples.workspace_id", "samples.id"],
            name="fk_files_workspace_id_sample_id_samples",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "test_run_id"],
            ["test_runs.workspace_id", "test_runs.id"],
            name="fk_files_workspace_id_test_run_id_test_runs",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by"], ["users.id"], name="fk_files_uploaded_by_users", ondelete="RESTRICT"
        ),
        sa.CheckConstraint(
            "kind IN ('raw','processed','image','chart','report','other')", name="ck_files_kind"
        ),
        sa.CheckConstraint(
            "source IN ('upload','bot','chart_studio','report')", name="ck_files_source"
        ),
        sa.CheckConstraint(
            "status IN ('pending','ready','failed','deleted')", name="ck_files_status"
        ),
        sa.CheckConstraint("size_bytes > 0", name="ck_files_size_positive"),
    )
    op.create_index("ix_files_workspace_run", "files", ["workspace_id", "test_run_id"])
    op.create_index("ix_files_workspace_sample", "files", ["workspace_id", "sample_id"])
    op.create_index(
        "ix_files_inbox",
        "files",
        ["workspace_id", "created_at"],
        postgresql_where=sa.text("sample_id IS NULL AND test_run_id IS NULL"),
    )
    op.create_index(
        "ix_files_pending_created",
        "files",
        ["created_at"],
        postgresql_where=sa.text("status = 'pending'"),
    )


def downgrade() -> None:
    op.drop_table("files")
