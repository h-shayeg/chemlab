from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    SmallInteger,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, CreatedAtMixin, IdMixin, SoftDeleteMixin


class File(IdMixin, CreatedAtMixin, SoftDeleteMixin, Base):
    __tablename__ = "files"
    __table_args__ = (
        UniqueConstraint("storage_key"),
        ForeignKeyConstraint(
            ["workspace_id", "sample_id"],
            ["samples.workspace_id", "samples.id"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "test_run_id"],
            ["test_runs.workspace_id", "test_runs.id"],
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "kind IN ('raw','processed','image','chart','report','other')", name="kind"
        ),
        CheckConstraint("source IN ('upload','bot','chart_studio','report')", name="source"),
        CheckConstraint("status IN ('pending','ready','failed','deleted')", name="status"),
        CheckConstraint("size_bytes > 0", name="size_positive"),
        Index("ix_files_workspace_run", "workspace_id", "test_run_id"),
        Index("ix_files_workspace_sample", "workspace_id", "sample_id"),
        Index(
            "ix_files_inbox",
            "workspace_id",
            "created_at",
            postgresql_where=text("sample_id IS NULL AND test_run_id IS NULL"),
        ),
        Index(
            "ix_files_pending_created",
            "created_at",
            postgresql_where=text("status = 'pending'"),
        ),
        Index(
            "ix_files_unpurged",
            "deleted_at",
            postgresql_where=text("status = 'deleted' AND purged_at IS NULL"),
        ),
        Index(
            "ix_files_unprocessed",
            "confirmed_at",
            postgresql_where=text("status = 'ready' AND sha256 IS NULL"),
        ),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("workspaces.id", ondelete="RESTRICT"),
        nullable=False,
    )
    sample_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    test_run_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    storage_key: Mapped[str] = mapped_column(Text, nullable=False)
    original_name: Mapped[str] = mapped_column(Text, nullable=False)
    mime_type: Mapped[str] = mapped_column(Text, nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256: Mapped[str | None] = mapped_column(Text, nullable=True)
    thumbnail_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    # When the cleanup removed the object from the store; the row itself stays.
    purged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # The chart preview of an instrument file; large, so loaded only when asked for.
    preview: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB(none_as_null=True), nullable=True, deferred=True
    )
    # Preview builds that started and left no result.
    preview_tries: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="0")
    # The text sent together with a file in Telegram.
    caption: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="pending")
    uploaded_by: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
