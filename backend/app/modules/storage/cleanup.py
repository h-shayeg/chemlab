"""Removing stored objects that nothing needs any more.

Both jobs start from database rows, never from a listing of the bucket, so an
object is only removed when its own row says so. The row stays, marked purged.
"""

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.core.uow import uow
from app.modules.storage import repository
from app.modules.storage.models import File
from app.modules.storage.processing import thumbnail_key
from app.modules.storage.provider import StorageProvider

# An upload URL lives 15 minutes, so nothing can still be uploading after this.
ABANDONED_AFTER = timedelta(hours=24)
# How long a deleted file can still be rescued by hand.
DELETED_KEPT_FOR = timedelta(days=7)
BATCH = 500

Lock = Callable[[AsyncSession, UUID, datetime], Awaitable[File | None]]


async def _purge(
    storage: StorageProvider, ids: list[UUID], lock: Lock, before: datetime, now: datetime
) -> int:
    """One transaction per file, so one failure does not hold back the others."""
    purged = 0
    for file_id in ids:
        try:
            async with uow() as unit:
                file = await lock(unit.session, file_id, before)
                if file is None:
                    continue
                await storage.delete(file.storage_key)
                # By name, not by column: the preview may exist without being recorded.
                await storage.delete(thumbnail_key(file.storage_key))
                if file.status != "deleted":
                    file.status = "deleted"
                    file.deleted_at = now
                file.purged_at = now
            purged += 1
        except Exception as error:
            get_logger().warning("purge_failed", file_id=str(file_id), error=type(error).__name__)
    return purged


async def purge_abandoned_uploads(storage: StorageProvider) -> int:
    now = datetime.now(UTC)
    before = now - ABANDONED_AFTER
    async with uow() as unit:
        ids = await repository.abandoned_ids(unit.session, before, BATCH)
    return await _purge(storage, ids, repository.lock_abandoned, before, now)


async def purge_deleted_files(storage: StorageProvider) -> int:
    now = datetime.now(UTC)
    before = now - DELETED_KEPT_FOR
    async with uow() as unit:
        ids = await repository.expired_ids(unit.session, before, BATCH)
    return await _purge(storage, ids, repository.lock_expired, before, now)
