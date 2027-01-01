"""Background worker: arq app.worker.WorkerSettings"""

from typing import Any, ClassVar

from aiogram import Bot
from arq.connections import RedisSettings
from arq.cron import CronJob, cron
from arq.worker import Function, func

from app.core.config import get_settings
from app.core.db import get_engine
from app.core.logging import configure_logging, get_logger
from app.core.queue import close_queue
from app.jobs import file_processing, reports
from app.jobs.telegram_files import MAX_TRIES, ingest_telegram_file
from app.modules.reports.tasks import REPORT_JOB
from app.modules.storage.provider import close_storage
from app.modules.storage.tasks import PREVIEW_JOB, PROCESS_JOB


async def startup(ctx: dict[str, Any]) -> None:
    settings = get_settings()
    configure_logging(settings.app_env)
    token = settings.telegram_bot_token.strip()
    if token:
        ctx["bot"] = Bot(token=token)
    else:
        # Without a token the bot is off too, so no job can arrive.
        get_logger().warning("bot_disabled")


async def shutdown(ctx: dict[str, Any]) -> None:
    if "bot" in ctx:
        await ctx["bot"].session.close()
    await close_storage()
    await close_queue()
    await get_engine().dispose()


class WorkerSettings:
    functions: ClassVar[list[Function]] = [
        func(ingest_telegram_file, name="ingest_telegram_file", max_tries=MAX_TRIES),
        func(
            file_processing.post_process_file,
            name=PROCESS_JOB,
            max_tries=file_processing.MAX_TRIES,
            # Reading a 500 MB file takes a while.
            timeout=600,
            # A kept result would stop the hourly job from queueing the file again.
            keep_result=0,
        ),
        func(
            file_processing.build_file_preview,
            name=PREVIEW_JOB,
            max_tries=file_processing.MAX_TRIES,
            # A kept result would block a later build with the same job id.
            keep_result=0,
        ),
        func(
            reports.build_report,
            name=REPORT_JOB,
            max_tries=reports.MAX_TRIES,
            timeout=reports.TIMEOUT_SECONDS,
            keep_result=0,
        ),
    ]
    # Times are UTC. The nightly purge runs after the 23:30 backup.
    cron_jobs: ClassVar[list[CronJob]] = [
        cron(file_processing.purge_abandoned_uploads, minute=10, timeout=600),
        cron(file_processing.requeue_unprocessed, minute=25),
        cron(file_processing.purge_deleted_files, hour=0, minute=45, timeout=1800),
        cron(reports.sweep_reports, minute=set(range(2, 60, 5))),
    ]
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    on_startup = startup
    on_shutdown = shutdown
    # Each running job holds a file of up to 20 MB in memory.
    max_jobs = 4
    job_timeout = 120
    # How often the worker writes the key that `arq --check` reads.
    health_check_interval = 30
    # The chat message already tells the user the outcome.
    keep_result = 3600
