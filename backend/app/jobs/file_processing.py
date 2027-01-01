"""Worker side of the file jobs: post-processing and the two cleanups."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from arq import Retry

from app.core.errors import NotConfigured
from app.core.logging import get_logger
from app.core.uow import uow
from app.modules.storage import cleanup, preview, processing, repository, tasks
from app.modules.storage.provider import get_optional_storage, get_storage

MAX_TRIES = 3
# A file still unprocessed after this long has lost its job.
REQUEUE_AFTER = timedelta(minutes=10)
REQUEUE_LIMIT = 100


async def post_process_file(ctx: dict[str, Any], file_id: str) -> None:
    try:
        await processing.process_file(get_storage(), UUID(file_id))
    except NotConfigured:
        return
    except Exception as error:
        attempt: int = ctx["job_try"]
        get_logger().warning("processing_failed", error=type(error).__name__, attempt=attempt)
        if attempt < MAX_TRIES:
            raise Retry(defer=attempt * 30) from None


async def build_file_preview(ctx: dict[str, Any], file_id: str, test_type_code: str) -> None:
    try:
        await preview.build_preview(get_storage(), UUID(file_id), test_type_code)
    except NotConfigured:
        return
    except Exception as error:
        attempt: int = ctx["job_try"]
        get_logger().warning("preview_failed", error=type(error).__name__, attempt=attempt)
        if attempt < MAX_TRIES:
            raise Retry(defer=attempt * 5) from None


async def requeue_unprocessed(ctx: dict[str, Any]) -> None:
    async with uow() as unit:
        ids = await repository.unprocessed_ids(
            unit.session, datetime.now(UTC) - REQUEUE_AFTER, REQUEUE_LIMIT
        )
    for file_id in ids:
        await tasks.enqueue_processing(file_id, ctx["redis"])


async def purge_abandoned_uploads(ctx: dict[str, Any]) -> None:
    storage = get_optional_storage()
    if storage is None:
        return
    count = await cleanup.purge_abandoned_uploads(storage)
    if count:
        get_logger().info("purged_abandoned_uploads", count=count)


async def purge_deleted_files(ctx: dict[str, Any]) -> None:
    storage = get_optional_storage()
    if storage is None:
        return
    count = await cleanup.purge_deleted_files(storage)
    if count:
        get_logger().info("purged_deleted_files", count=count)
