from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.storage.models import File


def add(session: AsyncSession, file: File) -> None:
    session.add(file)


async def get(
    session: AsyncSession,
    workspace_id: UUID,
    file_id: UUID,
    *,
    for_update: bool = False,
) -> File | None:
    stmt = select(File).where(
        File.workspace_id == workspace_id,
        File.id == file_id,
        File.deleted_at.is_(None),
    )
    if for_update:
        stmt = stmt.with_for_update()
    return await session.scalar(stmt)


async def pending_bytes(session: AsyncSession, workspace_id: UUID, max_age: timedelta) -> int:
    """Size of the recent uploads that are not confirmed yet."""
    stmt = select(func.coalesce(func.sum(File.size_bytes), 0)).where(
        File.workspace_id == workspace_id,
        File.status == "pending",
        File.deleted_at.is_(None),
        File.created_at > func.now() - max_age,
    )
    return int(await session.scalar(stmt) or 0)


async def list_ready(
    session: AsyncSession,
    workspace_id: UUID,
    *,
    sample_id: UUID | None,
    test_run_id: UUID | None,
    limit: int,
    after: tuple[datetime, UUID] | None,
) -> list[File]:
    stmt = select(File).where(
        File.workspace_id == workspace_id,
        File.status == "ready",
        File.deleted_at.is_(None),
    )
    if sample_id is not None:
        stmt = stmt.where(File.sample_id == sample_id)
    if test_run_id is not None:
        stmt = stmt.where(File.test_run_id == test_run_id)
    if after is not None:
        stmt = stmt.where(tuple_(File.created_at, File.id) < after)
    stmt = stmt.order_by(File.created_at.desc(), File.id.desc()).limit(limit + 1)
    return list((await session.scalars(stmt)).all())


async def list_inbox(
    session: AsyncSession,
    workspace_id: UUID,
    *,
    uploaded_by: UUID | None,
    limit: int,
    after: tuple[datetime, UUID] | None,
) -> list[File]:
    """Ready files not attached to anything; uploaded_by None means everyone's."""
    stmt = select(File).where(
        File.workspace_id == workspace_id,
        File.status == "ready",
        File.deleted_at.is_(None),
        File.sample_id.is_(None),
        File.test_run_id.is_(None),
    )
    if uploaded_by is not None:
        stmt = stmt.where(File.uploaded_by == uploaded_by)
    if after is not None:
        stmt = stmt.where(tuple_(File.created_at, File.id) < after)
    stmt = stmt.order_by(File.created_at.desc(), File.id.desc()).limit(limit + 1)
    return list((await session.scalars(stmt)).all())


async def get_by_key(session: AsyncSession, workspace_id: UUID, storage_key: str) -> File | None:
    """Also finds deleted rows: a key is never used twice."""
    stmt = select(File).where(File.workspace_id == workspace_id, File.storage_key == storage_key)
    return await session.scalar(stmt)
