"""Chart previews of instrument files: asked for by the app, built by the worker."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from uuid import UUID

from app.core.context import Role, WorkspaceCtx
from app.core.errors import NotFound
from app.core.uow import UnitOfWork, uow
from app.modules.lab import run_service
from app.modules.parsers import service as parsers
from app.modules.storage import repository, tasks
from app.modules.storage.models import File
from app.modules.storage.provider import ObjectMissing, StorageProvider
from app.modules.storage.schemas import PreviewError, PreviewOut

# Builds that may die without leaving a result before the file is given up on.
MAX_BUILDS = 3

# One at a time, to stay inside the worker's memory.
_parse_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="parser")


def _current(file: File) -> PreviewOut | None:
    stored = file.preview
    if stored is None or stored.get("version") != parsers.VERSION:
        return None
    return PreviewOut.model_validate(stored["result"])


def _stored(result: PreviewOut) -> dict[str, object]:
    return {"version": parsers.VERSION, "result": result.model_dump(mode="json")}


def _failed(error: PreviewError) -> PreviewOut:
    return PreviewOut(status="failed", error=error)


async def get_preview(uow: UnitOfWork, ctx: WorkspaceCtx, file_id: UUID) -> PreviewOut:
    ctx.require(Role.viewer)
    file = await repository.get_with_preview(uow.session, file_id, workspace_id=ctx.workspace_id)
    if file is None or file.deleted_at is not None or file.status != "ready":
        raise NotFound("File not found")
    if file.test_run_id is None:
        return PreviewOut(status="unsupported", error="no_test_run")
    code = (await run_service.get_run(uow, ctx, file.test_run_id)).test_type_code
    if parsers.find(code, file.original_name) is None:
        return PreviewOut(status="unsupported", error="unsupported_format")
    if file.size_bytes > parsers.MAX_BYTES:
        return _failed("too_large")
    if (done := _current(file)) is not None:
        return done
    if file.preview_tries >= MAX_BUILDS:
        return _failed("unreadable")
    uow.after_commit(partial(tasks.enqueue_preview, file.id, code))
    return PreviewOut(status="pending")


async def _build(storage: StorageProvider, key: str, parser: parsers.Parser) -> PreviewOut:
    data = bytearray()
    try:
        async for chunk in storage.iter_chunks(key):
            data += chunk
            if len(data) > parsers.MAX_BYTES:
                return _failed("too_large")
    except ObjectMissing:
        return _failed("unreadable")
    loop = asyncio.get_running_loop()
    try:
        spectrum = await loop.run_in_executor(_parse_pool, parsers.parse, parser, bytes(data))
    except parsers.ParseError as error:
        return _failed(error.code)
    return PreviewOut(status="ready", data=spectrum)


async def _set_tries(file_id: UUID, change: int) -> None:
    async with uow() as unit:
        file = await repository.get_any(unit.session, file_id, for_update=True)
        if file is not None:
            file.preview_tries = max(file.preview_tries + change, 0)


async def build_preview(storage: StorageProvider, file_id: UUID, test_type_code: str) -> None:
    """Safe to run again: a current preview is left alone."""
    async with uow() as unit:
        file = await repository.get_with_preview(unit.session, file_id)
        if file is None or file.status != "ready" or _current(file) is not None:
            return
        parser = parsers.find(test_type_code, file.original_name)
        if parser is None or file.preview_tries >= MAX_BUILDS:
            return
        key = file.storage_key

    # Counted first, so that a file that kills the worker is not parsed forever.
    await _set_tries(file_id, 1)
    try:
        result = await _build(storage, key, parser)
    except Exception:
        # The store is down: that is not the file's fault.
        await _set_tries(file_id, -1)
        raise

    async with uow() as unit:
        file = await repository.get_with_preview(unit.session, file_id, for_update=True)
        if file is not None:
            file.preview = _stored(result)
            file.preview_tries = 0
