from datetime import date
from uuid import UUID

from fastapi import APIRouter

from app.api.deps import WorkspaceCtxDep
from app.core.gate import GateDep
from app.core.pagination import Page
from app.core.uow import UowDep
from app.modules.lab import sample_service
from app.modules.lab.schemas import (
    SampleIn,
    SampleOut,
    SamplePatch,
    SampleRepeatIn,
    SampleStatus,
)

router = APIRouter(
    prefix="/w/{ws}",
    tags=["samples"],
    dependencies=[GateDep],
)


@router.post("/samples", response_model=SampleOut, status_code=201)
async def create_sample(
    data: SampleIn,
    ctx: WorkspaceCtxDep,
    uow: UowDep,
) -> SampleOut:
    return await sample_service.create_sample(uow, ctx, data)


@router.get("/samples/{sample_id}", response_model=SampleOut)
async def get_sample(
    sample_id: UUID,
    ctx: WorkspaceCtxDep,
    uow: UowDep,
) -> SampleOut:
    return await sample_service.get_sample(uow, ctx, sample_id)


@router.patch("/samples/{sample_id}", response_model=SampleOut)
async def update_sample(
    sample_id: UUID,
    patch: SamplePatch,
    ctx: WorkspaceCtxDep,
    uow: UowDep,
) -> SampleOut:
    return await sample_service.update_sample(uow, ctx, sample_id, patch)


@router.delete("/samples/{sample_id}", status_code=204)
async def delete_sample(
    sample_id: UUID,
    ctx: WorkspaceCtxDep,
    uow: UowDep,
) -> None:
    await sample_service.delete_sample(uow, ctx, sample_id)


@router.post("/samples/{sample_id}/repeat", response_model=SampleOut, status_code=201)
async def repeat_sample(
    sample_id: UUID,
    data: SampleRepeatIn,
    ctx: WorkspaceCtxDep,
    uow: UowDep,
) -> SampleOut:
    return await sample_service.repeat_sample(uow, ctx, sample_id, data)


@router.get("/projects/{project_id}/samples", response_model=Page[SampleOut])
async def list_samples(
    project_id: UUID,
    ctx: WorkspaceCtxDep,
    uow: UowDep,
    status: SampleStatus | None = None,
    prefix: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int | None = None,
    cursor: str | None = None,
) -> Page[SampleOut]:
    return await sample_service.list_samples(
        uow,
        ctx,
        project_id,
        status=status,
        prefix=prefix,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
        cursor=cursor,
    )
