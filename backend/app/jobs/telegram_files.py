"""ingest_telegram_file: download a file sent to the bot and put it in the Inbox."""

from io import BytesIO
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import InlineKeyboardMarkup
from arq import Retry

from app.bot import quick_capture as qc
from app.core.errors import DomainError, Forbidden, NotConfigured, QuotaExceeded
from app.core.logging import get_logger
from app.core.uow import uow
from app.modules.storage import service as storage_service
from app.modules.storage.provider import get_storage
from app.modules.workspaces import service as workspaces_service
from app.modules.workspaces.schemas import TelegramUserIn

MAX_TRIES = 3


async def _edit_status(
    bot: Bot,
    job: dict[str, Any],
    text: str,
    markup: InlineKeyboardMarkup | None = None,
) -> None:
    try:
        await bot.edit_message_text(
            text,
            chat_id=job["chat_id"],
            message_id=job["status_message_id"],
            reply_markup=markup,
        )
    except TelegramBadRequest:
        # The user deleted the message, or a retry wrote the same text again.
        get_logger().info("quick_capture_edit_skipped")


async def _ingest(bot: Bot, job: dict[str, Any]) -> None:
    user = TelegramUserIn.model_validate(job["user"])
    storage = get_storage()
    buffer = BytesIO()
    await bot.download(job["file_id"], destination=buffer)
    data = buffer.getvalue()
    if not data:
        await _edit_status(bot, job, qc.EMPTY_TEXT)
        return
    async with uow() as unit:
        ctx = await workspaces_service.personal_context(unit, user)
        file = await storage_service.ingest_bot_file(
            unit,
            ctx,
            storage,
            source_ref=f"{job['chat_id']}-{job['message_id']}",
            original_name=job["name"],
            mime_type=job["mime_type"],
            data=data,
            # Jobs queued before captions were kept have no such key.
            caption=job.get("caption"),
        )
    if file.sample_id is not None:
        # Attached by an earlier run's buttons; keep what the message says now.
        return
    async with uow() as unit:
        text, markup = await qc.sample_prompt(unit, ctx, file.id, file.original_name)
    await _edit_status(bot, job, text, markup)


def _refusal(error: Exception) -> str | None:
    """Reply for a failure that trying again cannot fix."""
    if isinstance(error, QuotaExceeded):
        return qc.QUOTA_TEXT
    if isinstance(error, NotConfigured):
        return qc.NO_STORAGE_TEXT
    if isinstance(error, Forbidden):
        return qc.BLOCKED_TEXT
    if isinstance(error, TelegramBadRequest) and "too big" in error.message:
        return qc.TOO_BIG_TEXT
    if isinstance(error, DomainError):
        return qc.FAILED_TEXT
    return None


async def ingest_telegram_file(ctx: dict[str, Any], job: dict[str, Any]) -> None:
    bot: Bot = ctx["bot"]
    try:
        await _ingest(bot, job)
    except Exception as error:
        text = _refusal(error)
        if text is None:
            attempt: int = ctx["job_try"]
            # aiogram puts the bot token in download URLs, so no traceback or message.
            get_logger().warning("ingest_failed", error=type(error).__name__, attempt=attempt)
            if attempt < MAX_TRIES:
                raise Retry(defer=attempt * 10) from None
            text = qc.FAILED_TEXT
        try:
            await _edit_status(bot, job, text)
        except Exception as edit_error:
            get_logger().warning("ingest_reply_failed", error=type(edit_error).__name__)
