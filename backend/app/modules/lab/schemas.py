from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

ProjectStatus = Literal["active", "archived"]
ProjectTitle = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
]


class ProjectIn(BaseModel):
    title: ProjectTitle
    description: str | None = Field(default=None, max_length=2000)


class ProjectPatch(BaseModel):
    title: ProjectTitle | None = None
    description: str | None = Field(default=None, max_length=2000)
    status: ProjectStatus | None = None

    @field_validator("title", "status")
    @classmethod
    def _reject_null[T](cls, value: T | None) -> T:
        if value is None:
            raise ValueError("Field cannot be null")
        return value


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    description: str | None
    status: ProjectStatus
    created_by: UUID
    created_at: datetime
    updated_at: datetime
