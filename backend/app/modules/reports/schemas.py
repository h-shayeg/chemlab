from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

ReportScope = Literal["project", "sample", "run"]
ReportStatus = Literal["queued", "running", "done", "failed"]
# PDF joins this list when it can be produced.
ReportFormat = Literal["docx"]


class ReportIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scope_type: ReportScope
    scope_id: UUID
    format: ReportFormat = "docx"


class ReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    scope_type: ReportScope
    scope_id: UUID
    format: ReportFormat
    status: ReportStatus
    # not_found, storage_full, too_large, timeout or internal.
    error: str | None
    file_id: UUID | None
    download_url: str | None = None
    created_at: datetime
    finished_at: datetime | None
