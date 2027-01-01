from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select, tuple_, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.lab.models import Project, Sample, TestRun


async def get(
    session: AsyncSession,
    workspace_id: UUID,
    project_id: UUID,
) -> Project | None:
    stmt = select(Project).where(
        Project.workspace_id == workspace_id,
        Project.id == project_id,
        Project.deleted_at.is_(None),
    )
    return await session.scalar(stmt)


async def list_page(
    session: AsyncSession,
    workspace_id: UUID,
    status: str | None,
    limit: int,
    after: tuple[datetime, UUID] | None,
) -> list[Project]:
    stmt = select(Project).where(
        Project.workspace_id == workspace_id,
        Project.deleted_at.is_(None),
    )
    if status is not None:
        stmt = stmt.where(Project.status == status)
    if after is not None:
        stmt = stmt.where(tuple_(Project.created_at, Project.id) < after)
    stmt = stmt.order_by(Project.created_at.desc(), Project.id.desc()).limit(limit + 1)
    result = await session.scalars(stmt)
    return list(result.all())


def add(session: AsyncSession, project: Project) -> None:
    session.add(project)


async def soft_delete(
    session: AsyncSession,
    workspace_id: UUID,
    project_id: UUID,
) -> None:
    stmt = (
        update(Project)
        .where(
            Project.workspace_id == workspace_id,
            Project.id == project_id,
            Project.deleted_at.is_(None),
        )
        .values(deleted_at=func.now())
    )
    await session.execute(stmt)


async def count_records(session: AsyncSession) -> tuple[int, int, int]:
    """Projects, samples and runs of all workspaces, without the deleted ones."""
    counts = [
        select(func.count()).select_from(model).where(model.deleted_at.is_(None)).scalar_subquery()
        for model in (Project, Sample, TestRun)
    ]
    row = (await session.execute(select(*counts))).one()
    return row[0], row[1], row[2]
