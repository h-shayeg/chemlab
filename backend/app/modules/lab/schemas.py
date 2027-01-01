from datetime import date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)

ProjectStatus = Literal["active", "archived"]
ProjectTitle = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
]

SampleStatus = Literal["planned", "done", "failed"]
SamplePrefix = Annotated[
    str,
    StringConstraints(pattern=r"^[A-Za-z][A-Za-z0-9]{0,9}$"),
]
MaterialName = Annotated[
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


class Reagent(BaseModel):
    name: str
    amount: float | None = None
    unit: str | None = None


class SynthesisConditions(BaseModel):
    model_config = ConfigDict(extra="allow")

    temperature_c: float | None = None
    duration_min: float | None = None
    solvent: str | None = None
    molar_ratio: str | None = None
    atmosphere: str | None = None
    ph: float | None = Field(default=None, ge=0, le=14)
    reagents: list[Reagent] = Field(default_factory=list)


class SampleIn(BaseModel):
    project_id: UUID
    code_prefix: SamplePrefix
    material_name: MaterialName
    synthesis_date: date
    conditions: SynthesisConditions = Field(default_factory=SynthesisConditions)
    notes: str | None = Field(default=None, max_length=5000)
    status: SampleStatus = "done"
    metadata: dict[str, Any] = Field(default_factory=dict)


class QrTargetOut(BaseModel):
    workspace_id: UUID
    sample_id: UUID


class LabelLinkOut(BaseModel):
    path: str


class SampleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    code: str
    code_prefix: str
    batch_no: int
    material_name: str
    synthesis_date: date
    conditions: dict[str, Any]
    notes: str | None
    status: SampleStatus
    parent_sample_id: UUID | None
    qr_token: str
    metadata: dict[str, Any] = Field(
        validation_alias=AliasChoices("meta", "metadata"),
    )
    created_by: UUID
    created_at: datetime
    updated_at: datetime


class SearchHitOut(SampleOut):
    project_title: str


class SamplePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    material_name: MaterialName | None = None
    conditions: SynthesisConditions | None = None
    notes: str | None = Field(default=None, max_length=5000)
    status: SampleStatus | None = None
    metadata: dict[str, Any] | None = None

    @field_validator("material_name", "status", "conditions", "metadata")
    @classmethod
    def _reject_null[T](cls, value: T | None) -> T:
        if value is None:
            raise ValueError("Field cannot be null")
        return value


class SampleRepeatIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    synthesis_date: date
    material_name: MaterialName | None = None
    notes: str | None = Field(default=None, max_length=5000)
    status: SampleStatus = "done"


TestCategory = Literal[
    "spectroscopy",
    "microscopy",
    "structural",
    "thermal",
    "electrochemistry",
]


class TestTypeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    category: TestCategory
    name_en: str
    name_fa: str
    metadata_schema: dict[str, Any]
    schema_version: int
    sort_order: int


class RecordTotals(BaseModel):
    projects: int
    samples: int
    runs: int
