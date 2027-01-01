"""Quick Capture end to end: webhook update -> job -> buttons, with Telegram faked."""

from __future__ import annotations

from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
import pytest_asyncio
from aiogram import Bot, Dispatcher
from aiogram.client.session.base import BaseSession
from aiogram.methods import (
    AnswerCallbackQuery,
    EditMessageText,
    GetFile,
    SendMessage,
    TelegramMethod,
)
from aiogram.types import Chat, File, InlineKeyboardMarkup, Message, Update
from arq import Retry
from sqlalchemy import select

from app.bot import file_handlers
from app.bot import quick_capture as qc
from app.bot.app import build_dispatcher
from app.core import queue
from app.core.uow import UnitOfWork
from app.jobs import telegram_files
from app.modules.billing import entitlements
from app.modules.storage.models import File as FileRow
from app.modules.workspaces.models import Workspace

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from tests.integration.conftest import ApiEnv

ALICE = 910101
BOB = 910102
CONTENT = b"x,y\n1,2\n"


class FakeTelegramSession(BaseSession):
    def __init__(self) -> None:
        super().__init__()
        self.sent: list[TelegramMethod[Any]] = []
        self.download_error: Exception | None = None

    async def close(self) -> None:
        return None

    async def make_request(
        self,
        bot: Bot,
        method: TelegramMethod[Any],
        timeout: int | None = None,  # noqa: ASYNC109
    ) -> Any:
        self.sent.append(method)
        if isinstance(method, SendMessage):
            return Message(
                message_id=1000 + len(self.sent),
                date=datetime.now(UTC),
                chat=Chat(id=int(method.chat_id), type="private"),
                text=method.text,
            ).as_(bot)
        if isinstance(method, GetFile):
            if self.download_error is not None:
                raise self.download_error
            return File(file_id=method.file_id, file_unique_id="u", file_path="documents/a.csv")
        return True

    async def stream_content(
        self,
        url: str,
        headers: dict[str, Any] | None = None,
        timeout: int = 30,  # noqa: ASYNC109
        chunk_size: int = 65536,
        raise_for_status: bool = True,
    ) -> AsyncGenerator[bytes, None]:
        yield CONTENT

    def texts(self) -> list[str]:
        return [m.text for m in self.sent if isinstance(m, SendMessage | EditMessageText)]

    def last_keyboard(self) -> InlineKeyboardMarkup:
        edit = [m for m in self.sent if isinstance(m, EditMessageText)][-1]
        assert isinstance(edit.reply_markup, InlineKeyboardMarkup)
        return edit.reply_markup

    def alerts(self) -> list[str]:
        return [m.text for m in self.sent if isinstance(m, AnswerCallbackQuery) and m.text]


class FakeQueue:
    def __init__(self) -> None:
        self.jobs: list[dict[str, Any]] = []
        self.job_ids: list[str] = []
        self.to_process: list[str] = []

    async def enqueue_job(self, name: str, job: Any, *, _job_id: str) -> object:
        if name == "post_process_file":
            self.to_process.append(job)
            return object()
        assert name == "ingest_telegram_file"
        self.jobs.append(job)
        self.job_ids.append(_job_id)
        return object()


class Chatroom:
    """One bot, its dispatcher and what it sent."""

    def __init__(self, api: ApiEnv, jobs: FakeQueue) -> None:
        self.api = api
        self.jobs = jobs
        self.telegram = FakeTelegramSession()
        self.bot = Bot("123456:" + "A" * 35, session=self.telegram)
        self.dp: Dispatcher = build_dispatcher()
        self._update_id = 0

    async def _feed(self, payload: dict[str, Any]) -> None:
        self._update_id += 1
        update = Update.model_validate(
            {"update_id": self._update_id} | payload, context={"bot": self.bot}
        )
        await self.dp.feed_update(self.bot, update)

    async def send_file(
        self,
        *,
        user: int = ALICE,
        size: int = len(CONTENT),
        chat_type: str = "private",
        message_id: int = 7,
        caption: str | None = None,
    ) -> None:
        await self._feed(
            {
                "message": {
                    "message_id": message_id,
                    "date": 1700000000,
                    "chat": {"id": user, "type": chat_type},
                    "from": {"id": user, "is_bot": False, "first_name": "Alice"},
                    "caption": caption,
                    "document": {
                        "file_id": "tg-file",
                        "file_unique_id": "u",
                        "file_name": "طیف 1.csv",
                        "mime_type": "text/csv",
                        "file_size": size,
                    },
                }
            }
        )

    async def run_job(self, attempt: int = 1) -> None:
        ctx = {"bot": self.bot, "job_try": attempt}
        await telegram_files.ingest_telegram_file(ctx, self.jobs.jobs[-1])

    async def tap(self, data: str, *, user: int = ALICE) -> None:
        await self._feed(
            {
                "callback_query": {
                    "id": "1",
                    "chat_instance": "1",
                    "data": data,
                    "from": {"id": user, "is_bot": False, "first_name": "U"},
                    "message": {
                        "message_id": 1001,
                        "date": 1700000000,
                        "chat": {"id": user, "type": "private"},
                        "text": "…",
                    },
                }
            }
        )

    def button(self, index: int = 0) -> str:
        data = self.telegram.last_keyboard().inline_keyboard[index][0].callback_data
        assert data is not None
        return data


@pytest_asyncio.fixture
async def room(
    api: ApiEnv, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[Chatroom]:
    # Keep the fixture's users when a refused request rolls back.
    await session.commit()

    @asynccontextmanager
    async def _uow() -> AsyncIterator[UnitOfWork]:
        unit = UnitOfWork(session)
        try:
            yield unit
            await unit.commit()
        except BaseException:
            await unit.rollback()
            raise

    jobs = FakeQueue()
    monkeypatch.setattr(file_handlers, "uow", _uow)
    monkeypatch.setattr(telegram_files, "uow", _uow)
    monkeypatch.setattr(telegram_files, "get_storage", lambda: api.storage)
    monkeypatch.setattr(queue, "get_queue", lambda: jobs)
    chatroom = Chatroom(api, jobs)
    yield chatroom
    await chatroom.bot.session.close()


async def _sample(api: ApiEnv) -> str:
    base = f"/api/v1/w/{api.a_ws_id}"
    resp = await api.client.post(f"{base}/projects", json={"title": "P"}, headers=api.a_headers)
    assert resp.status_code == 201, resp.text
    resp = await api.client.post(
        f"{base}/samples",
        json={
            "project_id": resp.json()["id"],
            "code_prefix": "Cu",
            "material_name": "Cu catalyst",
            "synthesis_date": "2026-12-14",
        },
        headers=api.a_headers,
    )
    assert resp.status_code == 201, resp.text
    return str(resp.json()["id"])


async def _files(session: AsyncSession) -> list[FileRow]:
    rows = await session.scalars(select(FileRow).execution_options(populate_existing=True))
    return list(rows.all())


async def test_file_goes_to_inbox_and_then_to_a_sample(
    room: Chatroom, api: ApiEnv, session: AsyncSession
) -> None:
    sample_id = await _sample(api)
    await session.commit()

    await room.send_file(caption="  نمونه‌ی شسته‌شده\x00\nدو بار  ")
    assert room.telegram.texts() == [qc.RECEIVED_TEXT]
    assert room.jobs.job_ids == [f"ingest:{ALICE}:7"]
    await room.run_job()
    await room.run_job()  # a repeated job must not save a second copy

    assert room.jobs.to_process == [str((await _files(session))[0].id)]

    [row] = await _files(session)
    assert (row.source, row.status, row.sample_id) == ("bot", "ready", None)
    assert row.original_name == "طیف 1.csv"
    assert row.caption == "نمونه‌ی شسته‌شده\nدو بار"
    assert api.storage.objects[row.storage_key] == CONTENT
    assert len(api.storage.objects) == 1
    used = await session.scalar(
        select(Workspace.storage_used_bytes).where(Workspace.id == api.a_ws_id)
    )
    assert used == len(CONTENT)

    await room.tap(room.button())  # no runs yet: attached to the sample at once
    [row] = await _files(session)
    assert str(row.sample_id) == sample_id
    assert row.test_run_id is None
    listed = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/files?sample_id={sample_id}", headers=api.a_headers
    )
    assert [item["id"] for item in listed.json()["items"]] == [str(row.id)]


async def test_attach_to_a_test_run(room: Chatroom, api: ApiEnv, session: AsyncSession) -> None:
    sample_id = await _sample(api)
    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/runs",
        json={
            "sample_id": sample_id,
            "test_type_code": "XRD",
            "run_at": "2026-12-15T10:00:00Z",
            "metadata": {},
        },
        headers=api.a_headers,
    )
    assert resp.status_code == 201, resp.text
    run_id = resp.json()["id"]
    await session.commit()
    await room.send_file()
    await room.run_job()

    await room.tap(room.button())  # the sample has a run, so the bot asks which
    run_button = room.button(1)
    await room.tap(run_button)

    [row] = await _files(session)
    assert (str(row.sample_id), str(row.test_run_id)) == (sample_id, run_id)

    await room.tap(run_button)  # a second tap changes nothing
    assert room.telegram.alerts() == [qc.ALREADY_TEXT]


async def test_buttons_check_ownership(room: Chatroom, api: ApiEnv, session: AsyncSession) -> None:
    await _sample(api)
    await session.commit()
    await room.send_file()
    await room.run_job()
    [row] = await _files(session)
    alices_button = room.button()

    await room.tap(alices_button, user=BOB)

    assert room.telegram.alerts() == [qc.GONE_TEXT]
    [row] = await _files(session)
    assert row.sample_id is None


async def test_cannot_attach_to_another_workspace_sample(
    room: Chatroom, api: ApiEnv, session: AsyncSession
) -> None:
    sample_id = await _sample(api)
    await session.commit()
    await room.send_file(user=BOB)
    await room.run_job()
    [row] = await _files(session)

    await room.tap(qc.pack(qc.Choice("a", row.id, UUID(sample_id))), user=BOB)

    assert room.telegram.alerts() == [qc.GONE_TEXT]
    [row] = await _files(session)
    assert row.sample_id is None


async def test_too_big_file_gets_guidance_and_no_job(room: Chatroom) -> None:
    await room.send_file(size=qc.MAX_BOT_FILE_BYTES + 1)

    assert room.telegram.texts() == [qc.TOO_BIG_TEXT]
    assert room.jobs.jobs == []


async def test_files_in_groups_are_ignored(room: Chatroom) -> None:
    await room.send_file(chat_type="group")

    assert room.telegram.sent == []


async def test_full_workspace_keeps_nothing(
    room: Chatroom, api: ApiEnv, session: AsyncSession, uow: UnitOfWork
) -> None:
    await entitlements.set_override(
        uow, api.a_ws_id, entitlements.STORAGE_QUOTA_BYTES, len(CONTENT) - 1, reason="test"
    )
    await uow.commit()
    await room.send_file()
    await room.run_job()

    assert room.telegram.texts()[-1] == qc.QUOTA_TEXT
    assert await _files(session) == []
    assert api.storage.objects == {}


async def test_temporary_failure_is_retried_then_reported(room: Chatroom) -> None:
    await room.send_file()
    room.telegram.download_error = OSError("network down")

    with pytest.raises(Retry):
        await room.run_job(attempt=1)
    assert room.telegram.texts() == [qc.RECEIVED_TEXT]

    await room.run_job(attempt=telegram_files.MAX_TRIES)
    assert room.telegram.texts()[-1] == qc.FAILED_TEXT
