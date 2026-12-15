"""samples

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-15 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "sample_code_counters",
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("prefix", sa.Text(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("last_n", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_sample_code_counters_workspace_id_workspaces",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("workspace_id", "prefix", "day", name="pk_sample_code_counters"),
    )

    op.create_table(
        "samples",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("workspace_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("code_prefix", sa.Text(), nullable=False),
        sa.Column("batch_no", sa.Integer(), nullable=False),
        sa.Column("material_name", sa.Text(), nullable=False),
        sa.Column("synthesis_date", sa.Date(), nullable=False),
        sa.Column(
            "conditions",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), server_default="done", nullable=False),
        sa.Column("parent_sample_id", sa.Uuid(), nullable=True),
        sa.Column("qr_token", sa.Text(), nullable=False),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("schema_version", sa.SmallInteger(), server_default=sa.text("1"), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("parent_sample_id <> id", name="ck_samples_not_own_parent"),
        sa.CheckConstraint("status IN ('planned','done','failed')", name="ck_samples_status"),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_samples_created_by_users",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "parent_sample_id"],
            ["samples.workspace_id", "samples.id"],
            name="fk_samples_workspace_id_parent_sample_id_samples",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "project_id"],
            ["projects.workspace_id", "projects.id"],
            name="fk_samples_workspace_id_project_id_projects",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_samples"),
        sa.UniqueConstraint("qr_token", name="uq_samples_qr_token"),
        sa.UniqueConstraint("workspace_id", "code", name="uq_samples_workspace_id_code"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_samples_workspace_id_id"),
    )
    op.create_index(
        "ix_samples_workspace_project_date",
        "samples",
        ["workspace_id", "project_id", "synthesis_date"],
        unique=False,
    )
    op.create_index(
        "ix_samples_conditions",
        "samples",
        ["conditions"],
        unique=False,
        postgresql_using="gin",
        postgresql_ops={"conditions": "jsonb_path_ops"},
    )
    op.create_index(
        "ix_samples_metadata",
        "samples",
        ["metadata"],
        unique=False,
        postgresql_using="gin",
        postgresql_ops={"metadata": "jsonb_path_ops"},
    )


def downgrade() -> None:
    op.drop_index("ix_samples_metadata", table_name="samples")
    op.drop_index("ix_samples_conditions", table_name="samples")
    op.drop_index("ix_samples_workspace_project_date", table_name="samples")
    op.drop_table("samples")
    op.drop_table("sample_code_counters")
