import pytest
from aiogram import Bot
from aiogram.filters import CommandObject
from aiogram.types import InlineKeyboardMarkup, Update
from aiohttp.test_utils import TestClient, TestServer

from app.bot.app import ALLOWED_UPDATES, build_dispatcher, build_web_app, webhook_args
from app.bot.handlers import INVITE_TEXT, START_TEXT, handle_start
from app.bot.keyboards import START_BUTTON_TEXT, start_keyboard
from app.core import gate
from app.core.config import Settings, get_settings
from tests.fakes import FakeRedis

TEST_TOKEN = "123456:" + "A" * 35


def _chat_member_payload(
    *,
    chat_id: int = -100123,
    chat_username: str | None = "chemlab",
    user_id: int = 42,
    new_member: dict[str, object],
    old_status: str = "left",
    update_id: int = 1,
) -> dict[str, object]:
    user = {"id": user_id, "is_bot": False, "first_name": "Hadi"}
    chat: dict[str, object] = {"id": chat_id, "type": "channel", "title": "ChemLab"}
    if chat_username is not None:
        chat["username"] = chat_username
    return {
        "update_id": update_id,
        "chat_member": {
            "chat": chat,
            "from": {"id": 1, "is_bot": False, "first_name": "Admin"},
            "date": 1700000000,
            "old_chat_member": {"status": old_status, "user": user},
            "new_chat_member": new_member,
        },
    }


def _restricted_member(user_id: int, *, is_member: bool) -> dict[str, object]:
    return {
        "status": "restricted",
        "user": {"id": user_id, "is_bot": False, "first_name": "Hadi"},
        "is_member": is_member,
        "can_send_messages": False,
        "can_send_audios": False,
        "can_send_documents": False,
        "can_send_photos": False,
        "can_send_videos": False,
        "can_send_video_notes": False,
        "can_send_voice_notes": False,
        "can_send_polls": False,
        "can_send_other_messages": False,
        "can_add_web_page_previews": False,
        "can_react_to_messages": False,
        "can_edit_tag": False,
        "can_change_info": False,
        "can_invite_users": False,
        "can_pin_messages": False,
        "can_manage_topics": False,
        "until_date": 0,
    }


def test_start_keyboard() -> None:
    kb = start_keyboard("https://app.example.com/")
    assert len(kb.inline_keyboard) == 1
    assert len(kb.inline_keyboard[0]) == 1
    btn = kb.inline_keyboard[0][0]
    assert btn.text == START_BUTTON_TEXT
    assert btn.web_app is not None
    assert btn.web_app.url == "https://app.example.com/"


async def test_start_handler(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "webapp_url", "https://chemlab.example.com/")
    sent: list[tuple[str, InlineKeyboardMarkup | None]] = []

    class FakeMessage:
        async def answer(
            self,
            text: str,
            reply_markup: InlineKeyboardMarkup | None = None,
        ) -> None:
            sent.append((text, reply_markup))

    await handle_start(FakeMessage())  # type: ignore[arg-type]

    assert len(sent) == 1
    text, markup = sent[0]
    assert text == START_TEXT
    assert markup is not None
    btn = markup.inline_keyboard[0][0]
    assert btn.web_app is not None
    assert btn.web_app.url == "https://chemlab.example.com/"


async def test_chat_member_updates_gate_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_redis = FakeRedis()
    monkeypatch.setattr(gate, "get_redis", lambda: fake_redis)
    monkeypatch.setattr(get_settings(), "required_channel_id", "-100123")

    dp = build_dispatcher()
    bot = Bot(TEST_TOKEN)
    try:
        join_update = Update.model_validate(
            _chat_member_payload(
                user_id=42,
                new_member={
                    "status": "member",
                    "user": {"id": 42, "is_bot": False, "first_name": "Hadi"},
                },
            )
        )
        await dp.feed_update(bot, join_update)
        assert await fake_redis.get("gate:42") == "1"

        leave_update = Update.model_validate(
            _chat_member_payload(
                user_id=42,
                old_status="member",
                new_member={
                    "status": "left",
                    "user": {"id": 42, "is_bot": False, "first_name": "Hadi"},
                },
            )
        )
        await dp.feed_update(bot, leave_update)
        assert await fake_redis.get("gate:42") == "0"

        restricted_update = Update.model_validate(
            _chat_member_payload(
                user_id=43,
                new_member=_restricted_member(43, is_member=False),
            )
        )
        await dp.feed_update(bot, restricted_update)
        assert await fake_redis.get("gate:43") == "0"

        other_chat_update = Update.model_validate(
            _chat_member_payload(
                chat_id=-100999,
                chat_username="other",
                user_id=44,
                new_member={
                    "status": "member",
                    "user": {"id": 44, "is_bot": False, "first_name": "Other"},
                },
            )
        )
        await dp.feed_update(bot, other_chat_update)
        assert await fake_redis.get("gate:44") is None
    finally:
        await bot.session.close()


async def test_chat_member_matches_username_channel(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_redis = FakeRedis()
    monkeypatch.setattr(gate, "get_redis", lambda: fake_redis)
    monkeypatch.setattr(get_settings(), "required_channel_id", "@chemlab")

    dp = build_dispatcher()
    bot = Bot(TEST_TOKEN)
    try:
        update = Update.model_validate(
            _chat_member_payload(
                chat_id=-100555,
                chat_username="ChemLab",
                user_id=55,
                new_member={
                    "status": "member",
                    "user": {"id": 55, "is_bot": False, "first_name": "Sara"},
                },
            )
        )
        await dp.feed_update(bot, update)
        assert await fake_redis.get("gate:55") == "1"
    finally:
        await bot.session.close()


async def test_webhook_endpoint_and_healthz(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_redis = FakeRedis()
    monkeypatch.setattr(gate, "get_redis", lambda: fake_redis)
    monkeypatch.setattr(get_settings(), "required_channel_id", "-100123")

    secret = "webhook-secret-token"
    bot = Bot(TEST_TOKEN)
    dp = build_dispatcher()
    app = build_web_app(bot, dp, secret)
    payload = _chat_member_payload(
        user_id=77,
        new_member={
            "status": "member",
            "user": {"id": 77, "is_bot": False, "first_name": "Web"},
        },
    )

    async with TestClient(TestServer(app)) as client:
        health = await client.get("/tg/healthz")
        assert health.status == 200
        assert await health.text() == "ok"

        missing = await client.post("/tg/webhook", json=payload)
        assert missing.status == 401

        wrong = await client.post(
            "/tg/webhook",
            json=payload,
            headers={"X-Telegram-Bot-Api-Secret-Token": "wrong"},
        )
        assert wrong.status == 401

        ok = await client.post(
            "/tg/webhook",
            json=payload,
            headers={"X-Telegram-Bot-Api-Secret-Token": secret},
        )
        assert ok.status == 200
        assert await fake_redis.get("gate:77") == "1"


async def test_webhook_disabled_without_bot() -> None:
    dp = build_dispatcher()
    app = build_web_app(None, dp, "unused")

    async with TestClient(TestServer(app)) as client:
        health = await client.get("/tg/healthz")
        assert health.status == 200
        assert await health.text() == "ok"

        res = await client.post("/tg/webhook", json={})
        assert res.status == 404


def test_webhook_args_and_settings() -> None:
    settings = Settings(
        app_env="test",
        domain="example.com",
        telegram_webhook_secret="my-secret",
    )
    assert webhook_args(settings) == {
        "url": "https://example.com/tg/webhook",
        "secret_token": "my-secret",
        "allowed_updates": ALLOWED_UPDATES,
    }
    assert settings.webapp_url_resolved == "https://example.com/"

    with pytest.raises(ValueError, match="telegram_webhook_secret"):
        Settings(
            app_env="prod",
            jwt_secret="x" * 32,
            telegram_bot_token=TEST_TOKEN,
            telegram_webhook_secret="",
        )


async def test_start_with_an_invite_offers_to_join(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "webapp_url", "https://chemlab.example.com/")
    sent: list[tuple[str, InlineKeyboardMarkup | None]] = []

    class FakeMessage:
        async def answer(
            self,
            text: str,
            reply_markup: InlineKeyboardMarkup | None = None,
        ) -> None:
            sent.append((text, reply_markup))

    token = "Ab3_-" * 6 + "Zz"
    command = CommandObject(command="start", args=f"inv_{token}")
    await handle_start(FakeMessage(), command)  # type: ignore[arg-type]

    text, markup = sent[0]
    assert text == INVITE_TEXT
    assert markup is not None
    btn = markup.inline_keyboard[0][0]
    assert btn.web_app is not None
    assert btn.web_app.url == f"https://chemlab.example.com/join/{token}"
