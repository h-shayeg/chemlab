import re
from datetime import UTC, datetime, timedelta
from functools import partial
from uuid import UUID

from sqlalchemy import func

from app.core.config import get_settings
from app.core.context import Role, WorkspaceCtx
from app.core.errors import BadRequest, Conflict, NotFound, QuotaExceeded, UnprocessableEntity
from app.core.ids import new_id
from app.core.pagination import Page, clamp_limit, decode_cursor, encode_cursor
from app.core.uow import UnitOfWork
from app.modules.billing import entitlements
from app.modules.lab import run_service, sample_service
from app.modules.lab import service as project_service
from app.modules.storage import repository, tasks
from app.modules.storage.models import File
from app.modules.storage.processing import THUMBNAIL_TYPE
from app.modules.storage.provider import StorageProvider
from app.modules.storage.schemas import DownloadOut, FileOut, PresignIn, PresignOut
from app.modules.workspaces import service as workspaces_service

UPLOAD_URL_SECONDS = 900
DOWNLOAD_URL_SECONDS = 300
# Longer than a download link: the list stays on screen.
THUMBNAIL_URL_SECONDS = 3600
# How long an unconfirmed upload keeps its share of the quota.
PENDING_RESERVATION = timedelta(hours=1)


def _safe_name(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._")[-100:] or "file"


class FileDeleted(NotFound):
    default_message = "File was deleted"


class AlreadyAttached(Conflict):
    default_message = "File is already attached"


class ProjectArchived(Conflict):
    default_message = "Project is archived"


def _quota_exceeded(used: int, quota: int) -> QuotaExceeded:
    return QuotaExceeded(
        "Not enough storage space",
        extra={"used_bytes": used, "quota_bytes": quota},
    )


async def _quota(uow: UnitOfWork, ctx: WorkspaceCtx) -> int:
    ent = await entitlements.load(uow, ctx.workspace_id)
    return ent.get_int(entitlements.STORAGE_QUOTA_BYTES)


async def _get_file(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    file_id: UUID,
    *,
    for_update: bool = False,
) -> File:
    file = await repository.get(uow.session, ctx.workspace_id, file_id, for_update=for_update)
    if file is None:
        raise NotFound("File not found")
    return file


async def _file_out(file: File, storage: StorageProvider | None) -> FileOut:
    out = FileOut.model_validate(file)
    if storage is not None and file.thumbnail_key is not None:
        out.thumbnail_url = await storage.presign_view(
            file.thumbnail_key, THUMBNAIL_TYPE, THUMBNAIL_URL_SECONDS
        )
    return out


async def _page(rows: list[File], limit: int, storage: StorageProvider | None) -> Page[FileOut]:
    """rows holds one more than the page when there is a next one."""
    page_rows = rows[:limit]
    next_cursor = (
        encode_cursor(page_rows[-1].created_at, page_rows[-1].id) if len(rows) > limit else None
    )
    return Page(
        items=[await _file_out(row, storage) for row in page_rows],
        next_cursor=next_cursor,
    )


async def presign(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    storage: StorageProvider,
    data: PresignIn,
) -> PresignOut:
    ctx.require(Role.member)
    settings = get_settings()
    if data.size_bytes > settings.max_upload_bytes:
        raise UnprocessableEntity(
            "File is too large",
            extra={"details": [{"loc": ["body", "size_bytes"], "msg": "File is too large"}]},
        )

    sample_id = data.sample_id
    if data.test_run_id is not None:
        sample_id = (await run_service.get_run(uow, ctx, data.test_run_id)).sample_id
    assert sample_id is not None  # noqa: S101  PresignIn requires one target
    sample = await sample_service.get_sample(uow, ctx, sample_id)
    project = await project_service.get_project(uow, ctx, sample.project_id)
    if project.status == "archived":
        raise ProjectArchived()

    # The workspace lock keeps two parallel requests from both taking the last free space.
    used = await workspaces_service.lock_storage_used(uow, ctx.workspace_id)
    reserved = await repository.pending_bytes(uow.session, ctx.workspace_id, PENDING_RESERVATION)
    quota = await _quota(uow, ctx)
    if used + reserved + data.size_bytes > quota:
        raise _quota_exceeded(used, quota)

    file_id = new_id()
    now = datetime.now(UTC)
    key = f"ws/{ctx.workspace_id}/{now:%Y/%m}/{file_id}/{_safe_name(data.original_name)}"
    repository.add(
        uow.session,
        File(
            id=file_id,
            workspace_id=ctx.workspace_id,
            sample_id=sample_id,
            test_run_id=data.test_run_id,
            kind=data.kind,
            source="upload",
            storage_key=key,
            original_name=data.original_name,
            mime_type=data.content_type,
            size_bytes=data.size_bytes,
            status="pending",
            uploaded_by=ctx.user_id,
        ),
    )
    await uow.session.flush()
    url = await storage.presign_put(key, data.content_type, data.size_bytes, UPLOAD_URL_SECONDS)
    return PresignOut(
        file_id=file_id,
        upload_url=url,
        headers={"Content-Type": data.content_type},
        expires_in=UPLOAD_URL_SECONDS,
    )


async def confirm(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    storage: StorageProvider,
    file_id: UUID,
) -> FileOut:
    ctx.require(Role.member)
    file = await _get_file(uow, ctx, file_id, for_update=True)
    if file.status == "ready":
        # A retried confirm must not count the file twice.
        return FileOut.model_validate(file)

    info = await storage.head(file.storage_key)
    if info is None:
        raise Conflict("File has not been uploaded yet")
    # On both refusals below the row stays pending and only the object is dropped.
    if info.size != file.size_bytes:
        await storage.delete(file.storage_key)
        raise Conflict("Uploaded size does not match")
    quota = await _quota(uow, ctx)
    if not await workspaces_service.add_storage_used(uow, ctx.workspace_id, info.size, quota):
        await storage.delete(file.storage_key)
        used = await workspaces_service.lock_storage_used(uow, ctx.workspace_id)
        raise _quota_exceeded(used, quota)

    file.status = "ready"
    file.confirmed_at = func.now()
    uow.after_commit(partial(tasks.enqueue_processing, file.id))
    await uow.session.flush()
    await uow.session.refresh(file)
    return FileOut.model_validate(file)


async def ingest_bot_file(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    storage: StorageProvider,
    *,
    source_ref: str,
    original_name: str,
    mime_type: str,
    data: bytes,
    caption: str | None = None,
) -> FileOut:
    """Save a file sent to the bot, not yet attached to anything (the Inbox).

    source_ref names the Telegram message, so running the same job again returns
    the file saved the first time instead of making a copy.
    """
    ctx.require(Role.member)
    size = len(data)
    # The lock also serialises two runs of the same job.
    used = await workspaces_service.lock_storage_used(uow, ctx.workspace_id)
    key = f"ws/{ctx.workspace_id}/bot/{source_ref}/{_safe_name(original_name)}"
    existing = await repository.get_by_key(uow.session, ctx.workspace_id, key)
    if existing is not None:
        if existing.deleted_at is not None:
            raise FileDeleted()
        return FileOut.model_validate(existing)

    quota = await _quota(uow, ctx)
    reserved = await repository.pending_bytes(uow.session, ctx.workspace_id, PENDING_RESERVATION)
    if used + reserved + size > quota:
        raise _quota_exceeded(used, quota)

    # A retry writes the same key again, so a failed commit leaves no second object.
    await storage.put_bytes(key, data, mime_type)
    file = File(
        id=new_id(),
        workspace_id=ctx.workspace_id,
        kind="image" if mime_type.startswith("image/") else "other",
        source="bot",
        storage_key=key,
        original_name=original_name,
        caption=caption,
        mime_type=mime_type,
        size_bytes=size,
        status="ready",
        uploaded_by=ctx.user_id,
        confirmed_at=func.now(),
    )
    repository.add(uow.session, file)
    if not await workspaces_service.add_storage_used(uow, ctx.workspace_id, size, quota):
        await storage.delete(key)
        raise _quota_exceeded(used, quota)
    uow.after_commit(partial(tasks.enqueue_processing, file.id))
    await uow.session.flush()
    await uow.session.refresh(file)
    return FileOut.model_validate(file)


async def _get_inbox_row(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    file_id: UUID,
    *,
    for_update: bool = False,
) -> File:
    file = await _get_file(uow, ctx, file_id, for_update=for_update)
    if file.status != "ready" or file.source == "report":
        raise NotFound("File not found")
    if file.uploaded_by != ctx.user_id:
        ctx.require(Role.admin)
    if file.sample_id is not None or file.test_run_id is not None:
        raise AlreadyAttached()
    return file


async def get_inbox_file(uow: UnitOfWork, ctx: WorkspaceCtx, file_id: UUID) -> FileOut:
    """A file the caller may still attach: theirs, ready and not attached yet."""
    ctx.require(Role.member)
    return FileOut.model_validate(await _get_inbox_row(uow, ctx, file_id))


async def attach(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    file_id: UUID,
    *,
    sample_id: UUID | None = None,
    test_run_id: UUID | None = None,
) -> FileOut:
    """Move an Inbox file to a sample or to one of a sample's test runs."""
    ctx.require(Role.member)
    if (sample_id is None) == (test_run_id is None):
        raise BadRequest("Give exactly one of sample_id or test_run_id")
    file = await _get_inbox_row(uow, ctx, file_id, for_update=True)
    if test_run_id is not None:
        sample_id = (await run_service.get_run(uow, ctx, test_run_id)).sample_id
    assert sample_id is not None  # noqa: S101
    sample = await sample_service.get_sample(uow, ctx, sample_id)
    project = await project_service.get_project(uow, ctx, sample.project_id)
    if project.status == "archived":
        raise ProjectArchived()
    file.sample_id = sample_id
    file.test_run_id = test_run_id
    await uow.session.flush()
    return FileOut.model_validate(file)


async def download(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    storage: StorageProvider,
    file_id: UUID,
) -> DownloadOut:
    ctx.require(Role.viewer)
    file = await _get_file(uow, ctx, file_id)
    if file.status != "ready":
        raise NotFound("File not found")
    url = await storage.presign_get(file.storage_key, file.original_name, DOWNLOAD_URL_SECONDS)
    return DownloadOut(url=url, expires_in=DOWNLOAD_URL_SECONDS)


async def delete_file(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    storage: StorageProvider,
    file_id: UUID,
) -> None:
    ctx.require(Role.member)
    file = await _get_file(uow, ctx, file_id, for_update=True)
    if file.uploaded_by != ctx.user_id:
        ctx.require(Role.admin)
    if file.status == "ready":
        # The object stays for a while (purged by the cleanup job); the space is free now.
        await workspaces_service.release_storage_used(uow, ctx.workspace_id, file.size_bytes)
    else:
        # Never confirmed, so there is nothing worth keeping.
        uow.after_commit(partial(storage.delete, file.storage_key))
    file.status = "deleted"
    file.deleted_at = func.now()
    await uow.session.flush()


async def list_files(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    storage: StorageProvider | None,
    *,
    sample_id: UUID | None,
    test_run_id: UUID | None,
    limit: int | None,
    cursor: str | None,
) -> Page[FileOut]:
    ctx.require(Role.viewer)
    if (sample_id is None) == (test_run_id is None):
        raise BadRequest("Give exactly one of sample_id or test_run_id")
    # 404 for a target that is deleted or belongs to another workspace.
    if sample_id is not None:
        await sample_service.get_sample(uow, ctx, sample_id)
    if test_run_id is not None:
        await run_service.get_run(uow, ctx, test_run_id)

    page_limit = clamp_limit(limit)
    rows = await repository.list_ready(
        uow.session,
        ctx.workspace_id,
        sample_id=sample_id,
        test_run_id=test_run_id,
        limit=page_limit,
        after=decode_cursor(cursor) if cursor is not None else None,
    )
    return await _page(rows, page_limit, storage)


async def list_inbox(
    uow: UnitOfWork,
    ctx: WorkspaceCtx,
    storage: StorageProvider | None,
    *,
    limit: int | None,
    cursor: str | None,
) -> Page[FileOut]:
    """The files the caller may attach: their own, or everyone's for an admin."""
    ctx.require(Role.member)
    page_limit = clamp_limit(limit)
    rows = await repository.list_inbox(
        uow.session,
        ctx.workspace_id,
        uploaded_by=None if ctx.role in (Role.owner, Role.admin) else ctx.user_id,
        limit=page_limit,
        after=decode_cursor(cursor) if cursor is not None else None,
    )
    return await _page(rows, page_limit, storage)
