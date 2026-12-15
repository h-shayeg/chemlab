from uuid import UUID

from fastapi import APIRouter, Response

from app.api.deps import WorkspaceCtxDep
from app.core.gate import GateDep
from app.core.pagination import Page
from app.core.uow import UowDep
from app.modules.lab import run_service
from app.modules.lab.run_schemas import RunIn, RunOut, RunPatch, RunRerunIn, RunStatus

router = APIRouter(prefix="/w/{ws}", tags=["runs"], dependencies=[GateDep])


@router.post("/runs", status_code=201, response_model=RunOut)
async def create_run(
    data: RunIn,
    uow: UowDep,
    ctx: WorkspaceCtxDep,
) -> RunOut:
    return await run_service.create_run(uow, ctx, data)


@router.get("/runs/{run_id}", response_model=RunOut)
async def get_run(
    run_id: UUID,
    uow: UowDep,
    ctx: WorkspaceCtxDep,
) -> RunOut:
    return await run_service.get_run(uow, ctx, run_id)


@router.patch("/runs/{run_id}", response_model=RunOut)
async def update_run(
    run_id: UUID,
    data: RunPatch,
    uow: UowDep,
    ctx: WorkspaceCtxDep,
) -> RunOut:
    return await run_service.update_run(uow, ctx, run_id, data)


@router.delete("/runs/{run_id}", status_code=204, response_class=Response)
async def delete_run(
    run_id: UUID,
    uow: UowDep,
    ctx: WorkspaceCtxDep,
) -> Response:
    await run_service.delete_run(uow, ctx, run_id)
    return Response(status_code=204)


@router.post("/runs/{run_id}/rerun", status_code=201, response_model=RunOut)
async def rerun(
    run_id: UUID,
    data: RunRerunIn,
    uow: UowDep,
    ctx: WorkspaceCtxDep,
) -> RunOut:
    return await run_service.rerun(uow, ctx, run_id, data)


@router.get("/runs/{run_id}/lineage", response_model=list[RunOut])
async def get_lineage(
    run_id: UUID,
    uow: UowDep,
    ctx: WorkspaceCtxDep,
) -> list[RunOut]:
    return await run_service.get_lineage(uow, ctx, run_id)


@router.get("/samples/{sample_id}/runs", response_model=Page[RunOut])
async def list_sample_runs(
    sample_id: UUID,
    uow: UowDep,
    ctx: WorkspaceCtxDep,
    test_type: str | None = None,
    status: RunStatus | None = None,
    limit: int | None = None,
    cursor: str | None = None,
) -> Page[RunOut]:
    return await run_service.list_sample_runs(
        uow,
        ctx,
        sample_id,
        test_type_code=test_type,
        status=status,
        limit=limit,
        cursor=cursor,
    )
