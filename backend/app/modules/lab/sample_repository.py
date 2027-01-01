from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import ColumnElement, Select, func, or_, select, tuple_
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.modules.lab.models import Project, Sample, SampleCodeCounter, TestRun


async def next_batch_no(
    session: AsyncSession,
    workspace_id: UUID,
    prefix: str,
    day: date,
) -> int:
    stmt = (
        pg_insert(SampleCodeCounter)
        .values(
            workspace_id=workspace_id,
            prefix=prefix,
            day=day,
            last_n=1,
        )
        .on_conflict_do_update(
            index_elements=[
                SampleCodeCounter.workspace_id,
                SampleCodeCounter.prefix,
                SampleCodeCounter.day,
            ],
            set_={"last_n": SampleCodeCounter.last_n + 1},
        )
        .returning(SampleCodeCounter.last_n)
    )
    result = await session.execute(stmt)
    return result.scalar_one()


async def get(
    session: AsyncSession,
    workspace_id: UUID,
    sample_id: UUID,
) -> Sample | None:
    stmt = select(Sample).where(
        Sample.workspace_id == workspace_id,
        Sample.id == sample_id,
        Sample.deleted_at.is_(None),
    )
    return await session.scalar(stmt)


async def find_by_qr_token(session: AsyncSession, qr_token: str) -> Sample | None:
    """Across all workspaces: the caller must check membership before using the result."""
    stmt = select(Sample).where(Sample.qr_token == qr_token, Sample.deleted_at.is_(None))
    return await session.scalar(stmt)


async def list_page(
    session: AsyncSession,
    workspace_id: UUID,
    project_id: UUID,
    *,
    status: str | None,
    prefix: str | None,
    date_from: date | None,
    date_to: date | None,
    limit: int,
    after: tuple[datetime, UUID] | None,
) -> list[Sample]:
    stmt = select(Sample).where(
        Sample.workspace_id == workspace_id,
        Sample.project_id == project_id,
        Sample.deleted_at.is_(None),
    )
    if status is not None:
        stmt = stmt.where(Sample.status == status)
    if prefix is not None:
        stmt = stmt.where(Sample.code_prefix == prefix)
    if date_from is not None:
        stmt = stmt.where(Sample.synthesis_date >= date_from)
    if date_to is not None:
        stmt = stmt.where(Sample.synthesis_date <= date_to)
    if after is not None:
        stmt = stmt.where(tuple_(Sample.created_at, Sample.id) < after)
    stmt = stmt.order_by(Sample.created_at.desc(), Sample.id.desc()).limit(limit + 1)
    result = await session.scalars(stmt)
    return list(result.all())


async def list_for_project(
    session: AsyncSession, workspace_id: UUID, project_id: UUID, limit: int
) -> list[Sample]:
    """A project's samples, oldest first."""
    stmt = (
        select(Sample)
        .where(
            Sample.workspace_id == workspace_id,
            Sample.project_id == project_id,
            Sample.deleted_at.is_(None),
        )
        .order_by(Sample.synthesis_date, Sample.created_at, Sample.id)
        .limit(limit)
    )
    return list((await session.scalars(stmt)).all())


def add(session: AsyncSession, sample: Sample) -> None:
    session.add(sample)


async def list_recent_active(session: AsyncSession, workspace_id: UUID, limit: int) -> list[Sample]:
    """Newest samples of the workspace whose project still accepts changes."""
    stmt = (
        select(Sample)
        .join(Project, Project.id == Sample.project_id)
        .where(
            Sample.workspace_id == workspace_id,
            Sample.deleted_at.is_(None),
            Project.status == "active",
            Project.deleted_at.is_(None),
        )
        .order_by(Sample.created_at.desc(), Sample.id.desc())
        .limit(limit)
    )
    return list((await session.scalars(stmt)).all())


# Arabic yeh and kaf, which some keyboards type in place of the Persian letters.
_ARABIC_LETTERS = "\u064a\u0643"
_PERSIAN_LETTERS = "\u06cc\u06a9"


def _contains_text(column: InstrumentedAttribute[str], needle: str) -> ColumnElement[bool]:
    needle = needle.translate(str.maketrans(_ARABIC_LETTERS, _PERSIAN_LETTERS))
    for special in ("\\", "%", "_"):
        needle = needle.replace(special, "\\" + special)
    folded = func.translate(column, _ARABIC_LETTERS, _PERSIAN_LETTERS)
    return folded.ilike(f"%{needle}%", escape="\\")


def search_stmt(
    workspace_id: UUID,
    *,
    text: str | None,
    test_type_code: str | None,
    date_from: date | None,
    date_to: date | None,
    conditions: dict[str, Any] | None,
    run_metadata: dict[str, Any] | None,
    limit: int,
    after: tuple[datetime, UUID] | None,
) -> Select[Sample, str]:
    """Samples of the workspace with their project title.

    JSONB filters use `@>` only, which is what the `jsonb_path_ops` GIN indexes serve.
    """
    stmt = (
        select(Sample, Project.title)
        .join(Project, Project.id == Sample.project_id)
        .where(
            Sample.workspace_id == workspace_id,
            Sample.deleted_at.is_(None),
            Project.deleted_at.is_(None),
        )
    )
    if text is not None:
        stmt = stmt.where(
            or_(_contains_text(Sample.code, text), _contains_text(Sample.material_name, text))
        )
    if date_from is not None:
        stmt = stmt.where(Sample.synthesis_date >= date_from)
    if date_to is not None:
        stmt = stmt.where(Sample.synthesis_date <= date_to)
    if conditions:
        stmt = stmt.where(Sample.conditions.contains(conditions))
    if test_type_code is not None or run_metadata:
        runs = select(TestRun.sample_id).where(
            TestRun.workspace_id == workspace_id,
            TestRun.deleted_at.is_(None),
        )
        if test_type_code is not None:
            runs = runs.where(TestRun.test_type_code == test_type_code)
        if run_metadata:
            runs = runs.where(TestRun.meta.contains(run_metadata))
        stmt = stmt.where(Sample.id.in_(runs))
    if after is not None:
        stmt = stmt.where(tuple_(Sample.created_at, Sample.id) < after)
    return stmt.order_by(Sample.created_at.desc(), Sample.id.desc()).limit(limit + 1)
