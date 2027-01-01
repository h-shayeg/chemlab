from datetime import datetime
from uuid import UUID

from sqlalchemy import select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.lab.models import TestRun


async def get(
    session: AsyncSession,
    workspace_id: UUID,
    run_id: UUID,
) -> TestRun | None:
    stmt = select(TestRun).where(
        TestRun.workspace_id == workspace_id,
        TestRun.id == run_id,
        TestRun.deleted_at.is_(None),
    )
    return await session.scalar(stmt)


def add(session: AsyncSession, run: TestRun) -> None:
    session.add(run)


async def list_for_sample(
    session: AsyncSession,
    workspace_id: UUID,
    sample_id: UUID,
    *,
    test_type_code: str | None = None,
    status: str | None = None,
    limit: int,
    after: tuple[datetime, UUID] | None = None,
) -> list[TestRun]:
    stmt = select(TestRun).where(
        TestRun.workspace_id == workspace_id,
        TestRun.sample_id == sample_id,
        TestRun.deleted_at.is_(None),
    )
    if test_type_code is not None:
        stmt = stmt.where(TestRun.test_type_code == test_type_code)
    if status is not None:
        stmt = stmt.where(TestRun.status == status)
    if after is not None:
        stmt = stmt.where(tuple_(TestRun.run_at, TestRun.id) < after)
    stmt = stmt.order_by(TestRun.run_at.desc(), TestRun.id.desc()).limit(limit + 1)
    result = await session.scalars(stmt)
    return list(result.all())


async def list_for_samples(
    session: AsyncSession, workspace_id: UUID, sample_ids: list[UUID], limit: int
) -> list[TestRun]:
    """The runs of several samples, oldest first."""
    stmt = (
        select(TestRun)
        .where(
            TestRun.workspace_id == workspace_id,
            TestRun.sample_id.in_(sample_ids),
            TestRun.deleted_at.is_(None),
        )
        .order_by(TestRun.run_at, TestRun.attempt_no, TestRun.id)
        .limit(limit)
    )
    return list((await session.scalars(stmt)).all())


async def has_live_children(
    session: AsyncSession,
    workspace_id: UUID,
    run_id: UUID,
) -> bool:
    stmt = (
        select(TestRun.id)
        .where(
            TestRun.workspace_id == workspace_id,
            TestRun.parent_run_id == run_id,
            TestRun.deleted_at.is_(None),
        )
        .limit(1)
    )
    return (await session.scalar(stmt)) is not None


async def list_lineage(
    session: AsyncSession,
    workspace_id: UUID,
    root_id: UUID,
    limit: int = 500,
) -> list[TestRun]:
    stmt = (
        select(TestRun)
        .where(
            TestRun.workspace_id == workspace_id,
            TestRun.lineage_root_id == root_id,
            TestRun.deleted_at.is_(None),
        )
        .order_by(TestRun.attempt_no.asc(), TestRun.run_at.asc(), TestRun.id.asc())
        .limit(limit)
    )
    return list((await session.scalars(stmt)).all())
