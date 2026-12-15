from functools import lru_cache
from typing import Protocol

from aiogram import Bot
from aiogram.types import ChatMemberRestricted

from app.core.config import get_settings

_MEMBER_STATUSES = frozenset({"creator", "administrator", "member"})


class TelegramClient(Protocol):
    async def is_chat_member(self, chat_id: int | str, user_id: int) -> bool: ...


def is_member_status(status: str, is_member: bool | None = None) -> bool:
    if status in _MEMBER_STATUSES:
        return True
    if status == "restricted":
        return bool(is_member)
    return False


def parse_chat_id(value: str) -> int | str:
    stripped = value.strip()
    try:
        return int(stripped)
    except ValueError:
        return stripped


class AiogramTelegram:
    def __init__(self, token: str) -> None:
        self._bot = Bot(token=token)

    async def is_chat_member(self, chat_id: int | str, user_id: int) -> bool:
        member = await self._bot.get_chat_member(chat_id=chat_id, user_id=user_id)
        restricted_member = member.is_member if isinstance(member, ChatMemberRestricted) else None
        return is_member_status(member.status, restricted_member)

    async def close(self) -> None:
        await self._bot.session.close()


@lru_cache
def get_telegram() -> TelegramClient:
    return AiogramTelegram(get_settings().telegram_bot_token)


async def close_telegram() -> None:
    if get_telegram.cache_info().currsize:
        client = get_telegram()
        if isinstance(client, AiogramTelegram):
            await client.close()
        get_telegram.cache_clear()
