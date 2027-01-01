from uuid import UUID

from app.core.context import Role, WorkspaceCtx
from app.core.errors import NotFound
from app.core.pagination import Page, clamp_limit, decode_cursor, encode_cursor
from app.core.uow import UnitOfWork
from app.modules.lab import repository
from app.modules.lab.models import Project
from app.modules.lab.schemas import (
    ProjectIn,
    ProjectOut,
    ProjectPatch,
    ProjectStatus,
    RecordTotals,
)


async def create_project(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    data: ProjectIn,
) -> ProjectOut:
    ctx.require(Role.member)
    project = Project(
        workspace_id=ctx.workspace_id,
        title=data.title,
        description=data.description,
        created_by=ctx.user_id,
    )
    repository.add(uow.session, project)
    await uow.session.flush()
    await uow.session.refresh(project)
    return ProjectOut.model_validate(project)


async def list_projects(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    status: ProjectStatus | None = None,
    limit: int | None = None,
    cursor: str | None = None,
) -> Page[ProjectOut]:
    ctx.require(Role.viewer)
    page_limit = clamp_limit(limit)
    after = decode_cursor(cursor) if cursor is not None else None
    rows = await repository.list_page(
        uow.session,
        ctx.workspace_id,
        status=status,
        limit=page_limit,
        after=after,
    )
    has_more = len(rows) > page_limit
    page_rows = rows[:page_limit]
    next_cursor = (
        encode_cursor(page_rows[-1].created_at, page_rows[-1].id)
        if has_more and page_rows
        else None
    )
    return Page(
        items=[ProjectOut.model_validate(row) for row in page_rows],
        next_cursor=next_cursor,
    )


async def get_project(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    project_id: UUID,
) -> ProjectOut:
    ctx.require(Role.viewer)
    project = await repository.get(uow.session, ctx.workspace_id, project_id)
    if project is None:
        raise NotFound("Project not found")
    return ProjectOut.model_validate(project)


async def update_project(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    project_id: UUID,
    patch: ProjectPatch,
) -> ProjectOut:
    ctx.require(Role.member)
    project = await repository.get(uow.session, ctx.workspace_id, project_id)
    if project is None:
        raise NotFound("Project not found")
    updates = patch.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(project, field, value)
    if updates:
        await uow.session.flush()
        await uow.session.refresh(project)
    return ProjectOut.model_validate(project)


async def delete_project(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    project_id: UUID,
) -> None:
    ctx.require(Role.admin)
    project = await repository.get(uow.session, ctx.workspace_id, project_id)
    if project is None:
        raise NotFound("Project not found")
    await repository.soft_delete(uow.session, ctx.workspace_id, project_id)
    await uow.session.refresh(project)


async def count_records(uow: UnitOfWork) -> RecordTotals:
    """For the platform admin: totals across every workspace."""
    projects, samples, runs = await repository.count_records(uow.session)
    return RecordTotals(projects=projects, samples=samples, runs=runs)
