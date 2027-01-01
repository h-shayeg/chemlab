"""Worker side of the reports."""

from typing import Any
from uuid import UUID

from arq import Retry

from app.core.logging import get_logger
from app.modules.reports import tasks, worker
from app.modules.storage.provider import get_storage

MAX_TRIES = 3
TIMEOUT_SECONDS = 300


async def build_report(ctx: dict[str, Any], job_id: str) -> None:
    storage = get_storage()
    try:
        await worker.run(storage, UUID(job_id))
    except tuple(worker.PERMANENT) as error:
        await worker.fail(storage, UUID(job_id), worker.PERMANENT[type(error)])
    except Exception as error:
        attempt: int = ctx["job_try"]
        get_logger().warning("report_failed", error=type(error).__name__, attempt=attempt)
        if attempt < MAX_TRIES:
            raise Retry(defer=attempt * 30) from None
        await worker.fail(storage, UUID(job_id), "internal")


async def sweep_reports(ctx: dict[str, Any]) -> None:
    failed, waiting = await worker.sweep()
    if failed:
        get_logger().warning("reports_timed_out", count=failed)
    for job_id in waiting:
        await tasks.enqueue_report(job_id, ctx["redis"])
