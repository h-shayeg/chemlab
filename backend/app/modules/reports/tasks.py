"""Putting report jobs on the queue. The job itself is in app.jobs."""

from uuid import UUID

from arq.connections import ArqRedis

from app.core import queue
from app.core.logging import get_logger

REPORT_JOB = "build_report"


async def enqueue_report(job_id: UUID, redis: ArqRedis | None = None) -> None:
    """Never fails the caller: the sweep picks up whatever was missed."""
    try:
        await (redis or queue.get_queue()).enqueue_job(
            REPORT_JOB, str(job_id), _job_id=f"report:{job_id}"
        )
    except Exception as error:
        get_logger().warning("report_enqueue_failed", error=type(error).__name__)
