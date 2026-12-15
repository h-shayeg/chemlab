from uuid import UUID

from fastapi import APIRouter

from app.api.deps import WorkspaceCtxDep
from app.core.gate import GateDep
from app.core.pagination import Page
from app.core.uow import UowDep
from app.modules.lab import service
from app.modules.lab.schemas import ProjectIn, ProjectOut, ProjectPatch, ProjectStatus

router = APIRouter(
    prefix="/w/{ws}/projects",
    tags=["projects"],
    dependencies=[GateDep],
)


@router.get("", response_model=Page[ProjectOut])
async def list_projects(
    ctx: WorkspaceCtxDep,
    uow: UowDep,
    status: ProjectStatus | None = None,
    limit: int | None = None,
    cursor: str | None = None,
) -> Page[ProjectOut]:
    return await service.list_projects(
        uow,
        ctx,
        status=status,
        limit=limit,
        cursor=cursor,
    )


@router.post("", response_model=ProjectOut, status_code=201)
async def create_project(
    data: ProjectIn,
    ctx: WorkspaceCtxDep,
    uow: UowDep,
) -> ProjectOut:
    return await service.create_project(uow, ctx, data)


@router.get("/{project_id}", response_model=ProjectOut)
async def get_project(
    project_id: UUID,
    ctx: WorkspaceCtxDep,
    uow: UowDep,
) -> ProjectOut:
    return await service.get_project(uow, ctx, project_id)


@router.patch("/{project_id}", response_model=ProjectOut)
async def update_project(
    project_id: UUID,
    patch: ProjectPatch,
    ctx: WorkspaceCtxDep,
    uow: UowDep,
) -> ProjectOut:
    return await service.update_project(uow, ctx, project_id, patch)


@router.delete("/{project_id}", status_code=204)
async def delete_project(
    project_id: UUID,
    ctx: WorkspaceCtxDep,
    uow: UowDep,
) -> None:
    await service.delete_project(uow, ctx, project_id)
