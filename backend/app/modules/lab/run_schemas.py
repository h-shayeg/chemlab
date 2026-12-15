from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import AliasChoices, AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints

RunStatus = Literal["pending", "valid", "failed", "needs_rerun"]
StrippedShortText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
]


class RunIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sample_id: UUID
    test_type_code: str = Field(min_length=1, max_length=20)
    run_at: AwareDatetime
    status: RunStatus = "pending"
    instrument: StrippedShortText | None = None
    operator: StrippedShortText | None = None
    notes: str | None = Field(default=None, max_length=5000)
    metadata: dict[str, Any] = Field(default_factory=dict)


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    sample_id: UUID
    test_type_code: str
    run_at: datetime
    status: RunStatus
    parent_run_id: UUID | None
    lineage_root_id: UUID
    attempt_no: int
    instrument: str | None
    operator: str | None
    notes: str | None
    metadata: dict[str, Any] = Field(validation_alias=AliasChoices("meta", "metadata"))
    schema_version: int
    created_by: UUID
    created_at: datetime
    updated_at: datetime
