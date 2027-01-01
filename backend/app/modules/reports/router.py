from uuid import UUID

from fastapi import APIRouter

from app.api.deps import GateDep, WorkspaceCtxDep
from app.core.uow import UowDep
from app.modules.reports import service
from app.modules.reports.schemas import ReportIn, ReportOut, ReportScope
from app.modules.storage.router import OptionalStorageDep, StorageDep

router = APIRouter(prefix="/w/{ws}/reports", tags=["reports"], dependencies=[GateDep])


@router.post("", status_code=202, response_model=ReportOut)
async def create_report(
    data: ReportIn,
    uow: UowDep,
    ctx: WorkspaceCtxDep,
    storage: StorageDep,  # refuses now, not in the worker, when no store is configured
) -> ReportOut:
    return await service.create(uow, ctx, data)


@router.get("", response_model=list[ReportOut])
async def list_reports(
    scope_type: ReportScope,
    scope_id: UUID,
    uow: UowDep,
    ctx: WorkspaceCtxDep,
) -> list[ReportOut]:
    return await service.list_for_scope(uow, ctx, scope_type, scope_id)


@router.get("/{report_id}", response_model=ReportOut)
async def get_report(
    report_id: UUID,
    uow: UowDep,
    ctx: WorkspaceCtxDep,
    storage: OptionalStorageDep,
) -> ReportOut:
    return await service.get(uow, ctx, storage, report_id)
