from functools import partial
from uuid import UUID

from app.core.context import Role, WorkspaceCtx
from app.core.errors import NotFound, TooManyRequests
from app.core.uow import UnitOfWork
from app.modules.billing import entitlements
from app.modules.reports import collect, repository, tasks
from app.modules.reports.models import ReportJob
from app.modules.reports.schemas import ReportIn, ReportOut
from app.modules.storage import repository as files
from app.modules.storage.provider import StorageProvider
from app.modules.workspaces import service as workspaces_service

MAX_UNFINISHED = 3
DOWNLOAD_URL_SECONDS = 300
LIST_LIMIT = 10


async def create(uow: UnitOfWork, ctx: WorkspaceCtx, data: ReportIn) -> ReportOut:
    ctx.require(Role.member)
    (await entitlements.load(uow, ctx.workspace_id)).require(entitlements.REPORT_ENABLED)
    await collect.find_scope(uow, ctx, data.scope_type, data.scope_id)

    # The workspace lock keeps two parallel requests from both adding a job.
    await workspaces_service.lock_storage_used(uow, ctx.workspace_id)
    # Asking again while the same report is being made returns that one.
    existing = await repository.find_unfinished(
        uow.session, ctx.workspace_id, data.scope_type, data.scope_id, data.format
    )
    if existing is not None:
        return ReportOut.model_validate(existing)
    if await repository.count_unfinished(uow.session, ctx.workspace_id) >= MAX_UNFINISHED:
        raise TooManyRequests("Wait for the reports in progress to finish")

    job = ReportJob(
        workspace_id=ctx.workspace_id,
        scope_type=data.scope_type,
        scope_id=data.scope_id,
        format=data.format,
        status="queued",
        created_by=ctx.user_id,
    )
    uow.session.add(job)
    await uow.session.flush()
    await uow.session.refresh(job)
    uow.after_commit(partial(tasks.enqueue_report, job.id))
    return ReportOut.model_validate(job)


async def list_for_scope(
    uow: UnitOfWork, ctx: WorkspaceCtx, scope_type: str, scope_id: UUID
) -> list[ReportOut]:
    """The latest reports of one thing. Download links come from the files API."""
    await collect.find_scope(uow, ctx, scope_type, scope_id)
    jobs = await repository.list_for_scope(
        uow.session, ctx.workspace_id, scope_type, scope_id, LIST_LIMIT
    )
    return [ReportOut.model_validate(job) for job in jobs]


async def get(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    storage: StorageProvider | None,
    job_id: UUID,
) -> ReportOut:
    ctx.require(Role.viewer)
    job = await repository.get(uow.session, ctx.workspace_id, job_id)
    if job is None:
        raise NotFound("Report not found")
    out = ReportOut.model_validate(job)
    if storage is not None and job.file_id is not None:
        # None once the file has been deleted.
        file = await files.get(uow.session, ctx.workspace_id, job.file_id)
        if file is not None and file.status == "ready":
            out.download_url = await storage.presign_get(
                file.storage_key, file.original_name, DOWNLOAD_URL_SECONDS
            )
    return out
