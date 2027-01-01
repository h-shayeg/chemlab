import re
from uuid import UUID

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardMarkup,
    Message,
    User,
)

from app.bot import quick_capture as qc
from app.bot.keyboards import start_keyboard
from app.core import queue, ratelimit
from app.core.config import get_settings
from app.core.context import WorkspaceCtx
from app.core.errors import Conflict, DomainError, Forbidden, NotFound, TooManyRequests
from app.core.logging import get_logger
from app.core.uow import UnitOfWork, uow
from app.modules.billing import access
from app.modules.lab import run_service, sample_service
from app.modules.storage import service as storage_service
from app.modules.workspaces import service as workspaces_service
from app.modules.workspaces.schemas import TelegramUserIn

FILES_PER_MINUTE = 30
SLOW_DOWN_TEXT = "فایل‌ها خیلی پشت سر هم اومدن. یک دقیقه‌ی دیگه بقیه رو بفرست."


def _user_in(user: User) -> TelegramUserIn:
    return TelegramUserIn(
        telegram_id=user.id,
        username=user.username,
        first_name=user.first_name,
        last_name=user.last_name,
        language_code=user.language_code,
    )


def _clean_name(name: str) -> str:
    return re.sub(r"[\x00-\x1f\x7f]", "", name).strip()[-255:]


# Telegram allows this much with Premium; Postgres refuses NUL characters.
MAX_CAPTION = 4096


def _clean_caption(caption: str | None) -> str | None:
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", caption or "").strip()
    return text[:MAX_CAPTION] or None


def _describe(message: Message) -> tuple[str, str, str, int | None] | None:
    """(file_id, name, mime type, size) of the file in a message."""
    stamp = f"{message.date:%Y%m%d_%H%M%S}"
    if message.photo:
        # The sizes are ordered; the last one is the best Telegram kept.
        photo = message.photo[-1]
        return photo.file_id, f"photo_{stamp}.jpg", "image/jpeg", photo.file_size
    media = message.document or message.video or message.audio
    if media is None:
        return None
    mime = media.mime_type or ""
    if len(mime) > 100 or not re.fullmatch(r"[\w.+-]+/[\w.+-]+", mime):
        mime = "application/octet-stream"
    name = _clean_name(media.file_name or "") or f"file_{stamp}"
    return media.file_id, name, mime, media.file_size


async def _passes_gate(telegram_id: int) -> bool:
    async with uow() as unit:
        return await access.passes_gate(unit, telegram_id)


async def handle_file(message: Message) -> None:
    sender = message.from_user
    described = _describe(message)
    if sender is None or sender.is_bot or described is None:
        return
    file_id, name, mime, size = described

    settings = get_settings()
    if not await _passes_gate(sender.id):
        await message.reply(qc.JOIN_TEXT.format(url=settings.channel_url).strip())
        return
    if size is not None and size > qc.MAX_BOT_FILE_BYTES:
        await message.reply(
            qc.TOO_BIG_TEXT, reply_markup=start_keyboard(settings.webapp_url_resolved)
        )
        return
    if size == 0:
        await message.reply(qc.EMPTY_TEXT)
        return
    try:
        await ratelimit.hit(f"ratelimit:bot_files:{sender.id}", FILES_PER_MINUTE)
    except TooManyRequests:
        await message.reply(SLOW_DOWN_TEXT)
        return

    # The worker edits this reply when the file is saved.
    status = await message.reply(qc.RECEIVED_TEXT)
    try:
        job = await queue.get_queue().enqueue_job(
            "ingest_telegram_file",
            {
                "user": _user_in(sender).model_dump(),
                "chat_id": message.chat.id,
                "message_id": message.message_id,
                "status_message_id": status.message_id,
                "file_id": file_id,
                "name": name,
                "mime_type": mime,
                "caption": _clean_caption(message.caption),
            },
            # Telegram resends an update it thinks was lost; one job per message.
            _job_id=f"ingest:{message.chat.id}:{message.message_id}",
        )
    except Exception:
        get_logger().exception("ingest_enqueue_failed")
        await status.edit_text(qc.FAILED_TEXT)
        return
    if job is None:
        await status.edit_text(qc.DUPLICATE_TEXT)


async def _apply(
    unit: UnitOfWork,
    ctx: WorkspaceCtx,
    choice: qc.Choice,
) -> tuple[str, InlineKeyboardMarkup | None]:
    """Carry out a tapped button; returns the new text and buttons of the message."""
    file = await storage_service.get_inbox_file(unit, ctx, choice.file_id)
    name = file.original_name
    if choice.action == "k":
        return qc.KEPT_TEXT.format(name=name), qc.inbox_keyboard()
    if choice.action == "l":
        return await qc.sample_prompt(unit, ctx, file.id, name)

    target_id: UUID = choice.target_id  # type: ignore[assignment]
    if choice.action == "r":
        run = await run_service.get_run(unit, ctx, target_id)
        await storage_service.attach(unit, ctx, file.id, test_run_id=run.id)
        sample = await sample_service.get_sample(unit, ctx, run.sample_id)
        target = f"یکی از آزمایش‌های نمونه‌ی {sample.code}"
        return qc.ATTACHED_TEXT.format(name=name, target=target), None

    sample = await sample_service.get_sample(unit, ctx, target_id)
    if choice.action == "s":
        runs = await run_service.list_sample_runs(unit, ctx, sample.id, limit=qc.RECENT_RUNS)
        if runs.items:
            return (
                qc.PICK_RUN_TEXT.format(name=name, code=sample.code),
                await qc.run_keyboard(unit, file.id, sample.id, runs.items),
            )
    await storage_service.attach(unit, ctx, file.id, sample_id=sample.id)
    target = f"نمونه‌ی {sample.code}"
    return qc.ATTACHED_TEXT.format(name=name, target=target), None


def _error_text(error: DomainError) -> str:
    if isinstance(error, storage_service.AlreadyAttached):
        return qc.ALREADY_TEXT
    if isinstance(error, storage_service.ProjectArchived):
        return qc.ARCHIVED_TEXT
    if isinstance(error, Forbidden):
        return qc.NOT_ALLOWED_TEXT
    if isinstance(error, NotFound | Conflict):
        return qc.GONE_TEXT
    return qc.FAILED_TEXT


async def handle_choice(query: CallbackQuery) -> None:
    choice = qc.unpack(query.data or "")
    if choice is None:
        await query.answer()
        return
    if not await _passes_gate(query.from_user.id):
        url = get_settings().channel_url
        await query.answer(qc.JOIN_TEXT.format(url=url).strip()[:200], show_alert=True)
        return
    try:
        # The tapping user's own workspace: someone else's file or sample is "not found".
        async with uow() as unit:
            ctx = await workspaces_service.personal_context(unit, _user_in(query.from_user))
            text, markup = await _apply(unit, ctx, choice)
    except DomainError as error:
        await query.answer(_error_text(error), show_alert=True)
        return
    await query.answer()
    if isinstance(query.message, Message):
        try:
            await query.message.edit_text(text, reply_markup=markup)
        except TelegramBadRequest:
            # A double tap: the message already says this.
            get_logger().info("quick_capture_edit_skipped")


def register(router: Router) -> None:
    private = F.chat.type == "private"
    router.message.register(handle_file, private, F.photo | F.document | F.video | F.audio)
    router.callback_query.register(handle_choice, F.data.startswith(qc.CALLBACK_PREFIX))
