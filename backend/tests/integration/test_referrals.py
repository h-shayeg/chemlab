from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

import pytest
from aiogram.filters import CommandObject
from aiogram.types import Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot import handlers
from app.core.config import get_settings
from app.core.uow import UnitOfWork
from app.modules.auth import service as auth_service
from app.modules.workspaces import service
from app.modules.workspaces.models import User
from app.modules.workspaces.schemas import TelegramUserIn
from tests.integration.test_auth_api import BOT_TOKEN, build_init_data


async def _user(session: AsyncSession, telegram_id: int) -> User:
    stmt = select(User).where(User.telegram_id == telegram_id)
    return (await session.execute(stmt, execution_options={"populate_existing": True})).scalar_one()


async def _inviter(uow: UnitOfWork, telegram_id: int) -> tuple[UUID, str]:
    await service.sign_in(uow, TelegramUserIn(telegram_id=telegram_id, first_name="Inviter"))
    user = await _user(uow.session, telegram_id)
    return user.id, user.ref_code


async def test_referrer_is_set_only_when_the_user_is_created(uow: UnitOfWork) -> None:
    first_id, first_code = await _inviter(uow, 920001)
    _, second_code = await _inviter(uow, 920002)
    invited = TelegramUserIn(telegram_id=920003, first_name="New")

    await service.sign_in(uow, invited, first_code)
    await service.sign_in(uow, invited, second_code)
    assert (await _user(uow.session, 920003)).referred_by_user_id == first_id


async def test_existing_user_and_unknown_code_get_no_referrer(uow: UnitOfWork) -> None:
    _, code = await _inviter(uow, 920011)
    _, own_code = await _inviter(uow, 920012)
    existing = TelegramUserIn(telegram_id=920012, first_name="Old")

    await service.sign_in(uow, existing, code)
    await service.sign_in(uow, existing, own_code)
    assert (await _user(uow.session, 920012)).referred_by_user_id is None

    await service.sign_in(uow, TelegramUserIn(telegram_id=920013, first_name="X"), "nosuchcode")
    assert (await _user(uow.session, 920013)).referred_by_user_id is None


async def test_mini_app_start_param_is_captured(
    uow: UnitOfWork,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "telegram_bot_token", BOT_TOKEN)
    inviter_id, code = await _inviter(uow, 920021)
    init_data = build_init_data(BOT_TOKEN, 920022, "New", extra={"start_param": f"ref_{code}"})

    await auth_service.telegram_sign_in(uow, init_data)
    assert (await _user(uow.session, 920022)).referred_by_user_id == inviter_id


async def test_bot_start_captures_referrer_and_sign_in_keeps_it(
    uow: UnitOfWork,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    @asynccontextmanager
    async def _test_uow() -> AsyncIterator[UnitOfWork]:
        yield uow

    monkeypatch.setattr(handlers, "uow", _test_uow)
    inviter_id, code = await _inviter(uow, 920031)
    replies: list[str] = []

    async def _answer(self: Message, text: str, **_kwargs: object) -> None:
        replies.append(text)

    monkeypatch.setattr(Message, "answer", _answer)
    message = Message.model_validate(
        {
            "message_id": 1,
            "date": 1700000000,
            "chat": {"id": 920032, "type": "private"},
            "from": {"id": 920032, "is_bot": False, "first_name": "New"},
            "text": f"/start ref_{code}",
        }
    )

    command = CommandObject(command="start", args=f"ref_{code}")
    await handlers.handle_start(message, command)
    assert replies == [handlers.START_TEXT]
    assert (await _user(uow.session, 920032)).referred_by_user_id == inviter_id

    signed_in = await service.sign_in(uow, TelegramUserIn(telegram_id=920032, first_name="New"))
    assert len(signed_in.workspaces) == 1
    assert (await _user(uow.session, 920032)).referred_by_user_id == inviter_id
