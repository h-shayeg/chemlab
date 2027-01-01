from datetime import date, datetime
from uuid import UUID

from sqlalchemy import select, tuple_
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.lab.models import Project, Sample, SampleCodeCounter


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
