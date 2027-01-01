"""Putting file jobs on the queue. The jobs themselves are in app.jobs."""

from uuid import UUID

from arq.connections import ArqRedis

from app.core import queue
from app.core.logging import get_logger

PROCESS_JOB = "post_process_file"
PREVIEW_JOB = "build_file_preview"


async def enqueue_processing(file_id: UUID, redis: ArqRedis | None = None) -> None:
    """Never fails the caller: the hourly job picks up whatever was missed."""
    try:
        await (redis or queue.get_queue()).enqueue_job(
            PROCESS_JOB, str(file_id), _job_id=f"process-file:{file_id}"
        )
    except Exception as error:
        get_logger().warning("processing_enqueue_failed", error=type(error).__name__)


async def enqueue_preview(file_id: UUID, test_type_code: str) -> None:
    """Never fails the caller: the app asks again, and that queues it again."""
    try:
        await queue.get_queue().enqueue_job(
            PREVIEW_JOB, str(file_id), test_type_code, _job_id=f"preview-file:{file_id}"
        )
    except Exception as error:
        get_logger().warning("preview_enqueue_failed", error=type(error).__name__)
