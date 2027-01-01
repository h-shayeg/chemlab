"""Background worker: arq app.worker.WorkerSettings"""

from typing import Any, ClassVar

from aiogram import Bot
from arq.connections import RedisSettings
from arq.worker import Function, func

from app.core.config import get_settings
from app.core.db import get_engine
from app.core.logging import configure_logging, get_logger
from app.jobs.telegram_files import MAX_TRIES, ingest_telegram_file
from app.modules.storage.provider import close_storage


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
    await get_engine().dispose()


class WorkerSettings:
    functions: ClassVar[list[Function]] = [
        func(ingest_telegram_file, name="ingest_telegram_file", max_tries=MAX_TRIES)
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
