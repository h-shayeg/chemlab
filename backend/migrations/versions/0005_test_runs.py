"""create test_runs table

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-15
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "test_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("sample_id", sa.Uuid(), nullable=False),
        sa.Column("test_type_code", sa.Text(), nullable=False),
        sa.Column("run_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default="pending"),
        sa.Column("parent_run_id", sa.Uuid(), nullable=True),
        sa.Column("lineage_root_id", sa.Uuid(), nullable=False),
        sa.Column("attempt_no", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("instrument", sa.Text(), nullable=True),
        sa.Column("operator", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("schema_version", sa.SmallInteger(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_test_runs"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_test_runs_workspace_id_id"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "sample_id"],
            ["samples.workspace_id", "samples.id"],
            name="fk_test_runs_workspace_id_sample_id_samples",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "parent_run_id"],
            ["test_runs.workspace_id", "test_runs.id"],
            name="fk_test_runs_workspace_id_parent_run_id_test_runs",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "lineage_root_id"],
            ["test_runs.workspace_id", "test_runs.id"],
            name="fk_test_runs_workspace_id_lineage_root_id_test_runs",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["test_type_code"],
            ["test_types.code"],
            name="fk_test_runs_test_type_code_test_types",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_test_runs_created_by_users",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "status IN ('pending','valid','failed','needs_rerun')",
            name="ck_test_runs_status",
        ),
        sa.CheckConstraint("parent_run_id <> id", name="ck_test_runs_not_own_parent"),
        sa.CheckConstraint(
            "(parent_run_id IS NULL AND attempt_no = 1 AND lineage_root_id = id) "
            "OR (parent_run_id IS NOT NULL AND attempt_no > 1 AND lineage_root_id <> id)",
            name="ck_test_runs_lineage",
        ),
    )
    op.create_index(
        "ix_test_runs_workspace_sample_run_at",
        "test_runs",
        ["workspace_id", "sample_id", "run_at"],
        unique=False,
    )
    op.create_index(
        "ix_test_runs_workspace_type_run_at",
        "test_runs",
        ["workspace_id", "test_type_code", "run_at"],
        unique=False,
    )
    op.create_index(
        "ix_test_runs_lineage",
        "test_runs",
        ["lineage_root_id", "attempt_no"],
        unique=False,
    )
    op.create_index(
        "ix_test_runs_workspace_parent",
        "test_runs",
        ["workspace_id", "parent_run_id"],
        unique=False,
    )
    op.create_index(
        "ix_test_runs_metadata",
        "test_runs",
        ["metadata"],
        unique=False,
        postgresql_using="gin",
        postgresql_ops={"metadata": "jsonb_path_ops"},
    )


def downgrade() -> None:
    op.drop_table("test_runs")
