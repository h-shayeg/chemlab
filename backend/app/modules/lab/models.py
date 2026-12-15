from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, CreatedAtMixin, IdMixin, SoftDeleteMixin, UpdatedAtMixin


class Project(IdMixin, CreatedAtMixin, UpdatedAtMixin, SoftDeleteMixin, Base):
    __tablename__ = "projects"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id"),
        CheckConstraint("status IN ('active','archived')", name="status"),
        Index(
            "ix_projects_workspace_status_created",
            "workspace_id",
            "status",
            "created_at",
        ),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("workspaces.id", ondelete="RESTRICT"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        server_default="active",
    )
    created_by: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )


class SampleCodeCounter(Base):
    __tablename__ = "sample_code_counters"

    workspace_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("workspaces.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    prefix: Mapped[str] = mapped_column(Text, primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    last_n: Mapped[int] = mapped_column(Integer, nullable=False)


class Sample(IdMixin, CreatedAtMixin, UpdatedAtMixin, SoftDeleteMixin, Base):
    __tablename__ = "samples"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id"),
        UniqueConstraint("workspace_id", "code"),
        UniqueConstraint("qr_token"),
        ForeignKeyConstraint(
            ["workspace_id", "project_id"],
            ["projects.workspace_id", "projects.id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "parent_sample_id"],
            ["samples.workspace_id", "samples.id"],
            ondelete="RESTRICT",
        ),
        CheckConstraint("status IN ('planned','done','failed')", name="status"),
        CheckConstraint("parent_sample_id <> id", name="not_own_parent"),
        Index(
            "ix_samples_workspace_project_date",
            "workspace_id",
            "project_id",
            "synthesis_date",
        ),
        Index(
            "ix_samples_conditions",
            "conditions",
            postgresql_using="gin",
            postgresql_ops={"conditions": "jsonb_path_ops"},
        ),
        Index(
            "ix_samples_metadata",
            "metadata",
            postgresql_using="gin",
            postgresql_ops={"metadata": "jsonb_path_ops"},
        ),
    )

    workspace_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    project_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    code: Mapped[str] = mapped_column(Text, nullable=False)
    code_prefix: Mapped[str] = mapped_column(Text, nullable=False)
    batch_no: Mapped[int] = mapped_column(Integer, nullable=False)
    material_name: Mapped[str] = mapped_column(Text, nullable=False)
    synthesis_date: Mapped[date] = mapped_column(Date, nullable=False)
    conditions: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        server_default="done",
    )
    parent_sample_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    qr_token: Mapped[str] = mapped_column(Text, nullable=False)
    meta: Mapped[dict[str, Any]] = mapped_column(
        "metadata",
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )
    schema_version: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
        server_default=text("1"),
    )
    created_by: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )


class TestType(Base):
    __tablename__ = "test_types"
    __table_args__ = (
        CheckConstraint(
            "category IN ('spectroscopy','microscopy','structural','thermal','electrochemistry')",
            name="category",
        ),
    )

    code: Mapped[str] = mapped_column(Text, primary_key=True)
    category: Mapped[str] = mapped_column(Text, nullable=False)
    name_en: Mapped[str] = mapped_column(Text, nullable=False)
    name_fa: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_schema: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    schema_version: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
        server_default=text("1"),
    )
    sort_order: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default=text("0"),
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("true"),
    )


class TestRun(IdMixin, CreatedAtMixin, UpdatedAtMixin, SoftDeleteMixin, Base):
    __tablename__ = "test_runs"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id"),
        ForeignKeyConstraint(
            ["workspace_id", "sample_id"],
            ["samples.workspace_id", "samples.id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "parent_run_id"],
            ["test_runs.workspace_id", "test_runs.id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "lineage_root_id"],
            ["test_runs.workspace_id", "test_runs.id"],
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('pending','valid','failed','needs_rerun')",
            name="status",
        ),
        CheckConstraint("parent_run_id <> id", name="not_own_parent"),
        CheckConstraint(
            "(parent_run_id IS NULL AND attempt_no = 1 AND lineage_root_id = id) "
            "OR (parent_run_id IS NOT NULL AND attempt_no > 1 AND lineage_root_id <> id)",
            name="lineage",
        ),
        Index(
            "ix_test_runs_workspace_sample_run_at",
            "workspace_id",
            "sample_id",
            "run_at",
        ),
        Index(
            "ix_test_runs_workspace_type_run_at",
            "workspace_id",
            "test_type_code",
            "run_at",
        ),
        Index("ix_test_runs_lineage", "lineage_root_id", "attempt_no"),
        Index("ix_test_runs_workspace_parent", "workspace_id", "parent_run_id"),
        Index(
            "ix_test_runs_metadata",
            "metadata",
            postgresql_using="gin",
            postgresql_ops={"metadata": "jsonb_path_ops"},
        ),
    )

    workspace_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    sample_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    test_type_code: Mapped[str] = mapped_column(
        Text,
        ForeignKey("test_types.code", ondelete="RESTRICT"),
        nullable=False,
    )
    run_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="pending")
    parent_run_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    lineage_root_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    attempt_no: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    instrument: Mapped[str | None] = mapped_column(Text, nullable=True)
    operator: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    meta: Mapped[dict[str, Any]] = mapped_column(
        "metadata",
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )
    schema_version: Mapped[int] = mapped_column(
        SmallInteger,
        nullable=False,
        server_default=text("1"),
    )
    created_by: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
