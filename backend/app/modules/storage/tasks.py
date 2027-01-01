"""Putting file jobs on the queue. The jobs themselves are in app.jobs."""

from uuid import UUID

from arq.connections import ArqRedis

from app.core import queue
from app.core.logging import get_logger

PROCESS_JOB = "post_process_file"


async def enqueue_processing(file_id: UUID, redis: ArqRedis | None = None) -> None:
    """Never fails the caller: the hourly job picks up whatever was missed."""
    try:
        await (redis or queue.get_queue()).enqueue_job(
            PROCESS_JOB, str(file_id), _job_id=f"process-file:{file_id}"
        )
    except Exception as error:
        get_logger().warning("processing_enqueue_failed", error=type(error).__name__)
