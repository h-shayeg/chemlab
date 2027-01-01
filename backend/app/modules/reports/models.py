from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, CreatedAtMixin, IdMixin


class ReportJob(IdMixin, CreatedAtMixin, Base):
    __tablename__ = "report_jobs"
    __table_args__ = (
        CheckConstraint("scope_type IN ('project','sample','run')", name="scope_type"),
        CheckConstraint("format IN ('docx','pdf')", name="format"),
        CheckConstraint("status IN ('queued','running','done','failed')", name="status"),
        Index("ix_report_jobs_workspace_created", "workspace_id", "created_at"),
    )

    workspace_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("workspaces.id", ondelete="RESTRICT"), nullable=False
    )
    scope_type: Mapped[str] = mapped_column(Text, nullable=False)
    scope_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    format: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="queued")
    file_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("files.id", ondelete="RESTRICT"), nullable=True
    )
    # A short code the app can translate, never the text of an exception.
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
