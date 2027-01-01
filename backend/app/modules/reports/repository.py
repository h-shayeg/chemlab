from datetime import datetime
from uuid import UUID

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.reports.models import ReportJob
from app.modules.storage.models import File

_UNFINISHED = ("queued", "running")


async def get(
    session: AsyncSession,
    workspace_id: UUID,
    job_id: UUID,
) -> ReportJob | None:
    stmt = select(ReportJob).where(ReportJob.workspace_id == workspace_id, ReportJob.id == job_id)
    return await session.scalar(stmt)


async def list_for_scope(
    session: AsyncSession, workspace_id: UUID, scope_type: str, scope_id: UUID, limit: int
) -> list[ReportJob]:
    """Newest first. A finished report whose file has been deleted is left out."""
    stmt = (
        select(ReportJob)
        .outerjoin(File, File.id == ReportJob.file_id)
        .where(
            ReportJob.workspace_id == workspace_id,
            ReportJob.scope_type == scope_type,
            ReportJob.scope_id == scope_id,
            or_(ReportJob.status != "done", File.status == "ready"),
        )
        .order_by(ReportJob.created_at.desc(), ReportJob.id.desc())
        .limit(limit)
    )
    return list((await session.scalars(stmt)).all())


async def find_unfinished(
    session: AsyncSession, workspace_id: UUID, scope_type: str, scope_id: UUID, fmt: str
) -> ReportJob | None:
    stmt = select(ReportJob).where(
        ReportJob.workspace_id == workspace_id,
        ReportJob.scope_type == scope_type,
        ReportJob.scope_id == scope_id,
        ReportJob.format == fmt,
        ReportJob.status.in_(_UNFINISHED),
    )
    return await session.scalar(stmt.limit(1))


async def count_unfinished(session: AsyncSession, workspace_id: UUID) -> int:
    stmt = select(func.count()).where(
        ReportJob.workspace_id == workspace_id, ReportJob.status.in_(_UNFINISHED)
    )
    return int(await session.scalar(stmt) or 0)


# The queries below serve the background jobs, which work across every workspace.


async def lock(session: AsyncSession, job_id: UUID) -> ReportJob | None:
    return await session.scalar(select(ReportJob).where(ReportJob.id == job_id).with_for_update())


async def fail_stale(session: AsyncSession, started_before: datetime, now: datetime) -> int:
    """Jobs whose worker stopped without saying how they ended."""
    stmt = (
        update(ReportJob)
        .where(ReportJob.status == "running", ReportJob.started_at < started_before)
        .values(status="failed", error="timeout", finished_at=now)
        .returning(ReportJob.id)
    )
    return len((await session.scalars(stmt)).all())


async def queued_ids(session: AsyncSession, created_before: datetime, limit: int) -> list[UUID]:
    stmt = (
        select(ReportJob.id)
        .where(ReportJob.status == "queued", ReportJob.created_at < created_before)
        .order_by(ReportJob.created_at)
        .limit(limit)
    )
    return list((await session.scalars(stmt)).all())
