from aiogram import Router
from aiogram.filters import CommandObject, CommandStart
from aiogram.types import (
    Chat,
    ChatMemberRestricted,
    ChatMemberUpdated,
    Message,
)

from app.bot import file_handlers
from app.bot.keyboards import join_keyboard, start_keyboard
from app.core import gate
from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.telegram import is_member_status, parse_chat_id
from app.core.uow import uow
from app.modules.workspaces import service as workspaces_service
from app.modules.workspaces.referral import parse_invite_token, parse_ref_code
from app.modules.workspaces.schemas import TelegramUserIn

START_TEXT = "سلام! ChemLab دفتر آزمایشگاه شما در تلگرام است. برای شروع دکمه زیر را بزنید."
INVITE_TEXT = "به یک فضای تیمی در ChemLab دعوت شده‌اید. برای دیدن جزئیات دکمه زیر را بزنید."


def _is_required_channel(chat: Chat, required_channel_id: str) -> bool:
    if not required_channel_id.strip():
        return False
    target = parse_chat_id(required_channel_id)
    if not target:
        return False
    if isinstance(target, int):
        return chat.id == target
    if not chat.username:
        return False
    return f"@{chat.username}".lower() == target.lower()


async def _capture_referral(message: Message, command: CommandObject | None) -> None:
    ref_code = parse_ref_code(command.args if command else None)
    if ref_code is None:
        return
    sender = message.from_user
    if sender is None or sender.is_bot:
        return
    data = TelegramUserIn(
        telegram_id=sender.id,
        username=sender.username,
        first_name=sender.first_name,
        last_name=sender.last_name,
        language_code=sender.language_code,
    )
    try:
        async with uow() as unit:
            await workspaces_service.register_referred_user(unit, data, ref_code)
    except Exception:
        # A lost referral must not leave the user without a reply to /start.
        get_logger().exception("referral_capture_failed")


async def handle_start(message: Message, command: CommandObject | None = None) -> None:
    settings = get_settings()
    token = parse_invite_token(command.args if command else None)
    if token is not None:
        await message.answer(
            INVITE_TEXT,
            reply_markup=join_keyboard(settings.webapp_url_resolved, token),
        )
        return
    await _capture_referral(message, command)
    await message.answer(
        START_TEXT,
        reply_markup=start_keyboard(settings.webapp_url_resolved),
    )


async def handle_chat_member(event: ChatMemberUpdated) -> None:
    settings = get_settings()
    if not _is_required_channel(event.chat, settings.required_channel_id):
        return
    new = event.new_chat_member
    restricted_is_member: bool | None = (
        new.is_member if isinstance(new, ChatMemberRestricted) else None
    )
    await gate.set_member(
        new.user.id,
        is_member_status(new.status, restricted_is_member),
    )


def make_router() -> Router:
    """A router can be attached to one dispatcher only, so each dispatcher gets its own."""
    router = Router()
    router.message.register(handle_start, CommandStart())
    router.chat_member.register(handle_chat_member)
    file_handlers.register(router)
    return router
