"""The steps of one report job. app.jobs.reports calls these from the worker."""

import asyncio
import hashlib
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func

from app.core.errors import NotFound
from app.core.ids import new_id
from app.core.uow import uow
from app.modules.billing import entitlements
from app.modules.reports import collect, document, repository
from app.modules.storage import repository as files
from app.modules.storage.models import File
from app.modules.storage.provider import StorageProvider
from app.modules.storage.service import PENDING_RESERVATION
from app.modules.workspaces import service as workspaces_service

DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
# Longer than the job timeout, so a job still running is never failed.
STALE_AFTER = timedelta(minutes=15)
# Long enough for a new job to have been picked up.
REQUEUE_AFTER = timedelta(minutes=2)
REQUEUE_LIMIT = 100


class StorageFull(Exception):
    pass


# Failures that trying again would not change.
PERMANENT: dict[type[Exception], str] = {
    NotFound: "not_found",
    collect.ReportTooLarge: "too_large",
    StorageFull: "storage_full",
}


def _file_name(title: str) -> str:
    return f"گزارش {' '.join(title.split())[:100]}.docx"


async def run(storage: StorageProvider, job_id: UUID) -> None:
    """Make the file for one job. Safe to call again after a failure."""
    async with uow() as unit:
        job = await repository.lock(unit.session, job_id)
        if job is None or job.status in ("done", "failed"):
            return
        job.status = "running"
        job.started_at = datetime.now(UTC)
        workspace_id, user_id = job.workspace_id, job.created_by
        scope_type, scope_id = job.scope_type, job.scope_id

    async with uow() as unit:
        # Checked again here: the person may have left the workspace since asking.
        ctx = await workspaces_service.load_ctx(unit, workspace_id, user_id)
        data = await collect.collect(unit, ctx, scope_type, scope_id)

    # Building the file takes seconds of CPU; other jobs must keep running.
    content = await asyncio.to_thread(document.render_docx, data)
    # One key per job, so a retry overwrites instead of leaving a second object.
    key = f"ws/{workspace_id}/reports/{job_id}/report.docx"
    await storage.put_bytes(key, content, DOCX_TYPE)

    async with uow() as unit:
        job = await repository.lock(unit.session, job_id)
        if job is None or job.status != "running":
            return
        used = await workspaces_service.lock_storage_used(unit, workspace_id)
        reserved = await files.pending_bytes(unit.session, workspace_id, PENDING_RESERVATION)
        ent = await entitlements.load(unit, workspace_id)
        quota = ent.get_int(entitlements.STORAGE_QUOTA_BYTES)
        fits = used + reserved + len(content) <= quota
        if not fits or not await workspaces_service.add_storage_used(
            unit, workspace_id, len(content), quota
        ):
            raise StorageFull()
        file = File(
            id=new_id(),
            workspace_id=workspace_id,
            kind="report",
            source="report",
            storage_key=key,
            original_name=_file_name(data.title),
            mime_type=DOCX_TYPE,
            size_bytes=len(content),
            # Known already, so the file needs no processing job.
            sha256=hashlib.sha256(content).hexdigest(),
            status="ready",
            uploaded_by=user_id,
            confirmed_at=func.now(),
        )
        files.add(unit.session, file)
        await unit.session.flush()
        job.status = "done"
        job.file_id = file.id
        job.finished_at = datetime.now(UTC)


async def fail(storage: StorageProvider, job_id: UUID, code: str) -> None:
    async with uow() as unit:
        job = await repository.lock(unit.session, job_id)
        if job is None or job.status in ("done", "failed"):
            return
        job.status = "failed"
        job.error = code
        job.finished_at = datetime.now(UTC)
        key = f"ws/{job.workspace_id}/reports/{job_id}/report.docx"
    # No file row points at the object, so nothing else would ever remove it.
    await storage.delete(key)


async def sweep() -> tuple[int, list[UUID]]:
    """Fail the jobs that died, and list the ones still waiting."""
    now = datetime.now(UTC)
    async with uow() as unit:
        failed = await repository.fail_stale(unit.session, now - STALE_AFTER, now)
        waiting = await repository.queued_ids(unit.session, now - REQUEUE_AFTER, REQUEUE_LIMIT)
    return failed, waiting
