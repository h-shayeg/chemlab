from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.modules.parsers.schemas import ParseErrorCode, Spectrum

FileKind = Literal["raw", "processed", "image", "chart", "report", "other"]
FileSource = Literal["upload", "bot", "chart_studio", "report"]
FileStatus = Literal["pending", "ready", "failed", "deleted"]

FileName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=255,
        pattern=r"^[^\x00-\x1f\x7f]+$",
    ),
]
MimeType = Annotated[
    str,
    StringConstraints(max_length=100, pattern=r"^[\w.+-]+/[\w.+-]+$"),
]


class PresignIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    original_name: FileName
    content_type: MimeType = "application/octet-stream"
    size_bytes: int = Field(gt=0)
    kind: FileKind = "other"
    sample_id: UUID | None = None
    test_run_id: UUID | None = None

    @model_validator(mode="after")
    def _one_target(self) -> Self:
        if (self.sample_id is None) == (self.test_run_id is None):
            raise ValueError("Give exactly one of sample_id or test_run_id")
        return self


class AssignIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sample_id: UUID | None = None
    test_run_id: UUID | None = None

    @model_validator(mode="after")
    def _one_target(self) -> Self:
        if (self.sample_id is None) == (self.test_run_id is None):
            raise ValueError("Give exactly one of sample_id or test_run_id")
        return self


class PresignOut(BaseModel):
    file_id: UUID
    upload_url: str
    # The PUT must send exactly these headers.
    headers: dict[str, str]
    expires_in: int


class DownloadOut(BaseModel):
    url: str
    expires_in: int


PreviewStatus = Literal["ready", "pending", "unsupported", "failed"]
PreviewError = Literal["no_test_run", "unsupported_format"] | ParseErrorCode


class PreviewOut(BaseModel):
    """pending: ask again shortly. data is set only when ready."""

    status: PreviewStatus
    error: PreviewError | None = None
    data: Spectrum | None = None


class FileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    sample_id: UUID | None
    test_run_id: UUID | None
    kind: FileKind
    source: FileSource
    original_name: str
    caption: str | None
    mime_type: str
    size_bytes: int
    status: FileStatus
    uploaded_by: UUID
    created_at: datetime
    confirmed_at: datetime | None
    # A short-lived link to a small preview, for images that have one.
    thumbnail_url: str | None = None
