from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import (
    Chat,
    ChatMemberRestricted,
    ChatMemberUpdated,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    WebAppInfo,
)

from app.core import gate
from app.core.config import get_settings
from app.core.telegram import is_member_status, parse_chat_id

START_TEXT = "سلام! ChemLab دفتر آزمایشگاه شما در تلگرام است. برای شروع دکمه زیر را بزنید."
START_BUTTON_TEXT = "باز کردن ChemLab"

router = Router()


def start_keyboard(webapp_url: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=START_BUTTON_TEXT,
                    web_app=WebAppInfo(url=webapp_url),
                )
            ]
        ]
    )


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


@router.message(CommandStart())
async def handle_start(message: Message) -> None:
    settings = get_settings()
    await message.answer(
        START_TEXT,
        reply_markup=start_keyboard(settings.webapp_url_resolved),
    )


@router.chat_member()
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
