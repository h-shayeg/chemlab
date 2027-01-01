from __future__ import annotations

import hashlib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from io import BytesIO
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
import pytest_asyncio
import time_machine
from PIL import Image
from sqlalchemy import select

from app.core.uow import UnitOfWork
from app.jobs import file_processing as jobs
from app.modules.storage import cleanup, processing, tasks
from app.modules.storage.models import File
from app.modules.workspaces.models import Workspace

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from tests.integration.conftest import ApiEnv


class Lab:
    """A sample to hang files on, and the queue as the services see it."""

    def __init__(self, api: ApiEnv, session: AsyncSession, uow: UnitOfWork) -> None:
        self.api = api
        self.session = session
        self.uow = uow
        self.queued: list[UUID] = []
        self.sample_id = ""

    @property
    def base(self) -> str:
        return f"/api/v1/w/{self.api.a_ws_id}"

    async def post(self, path: str, body: dict[str, Any] | None = None) -> Any:
        resp = await self.api.client.post(self.base + path, json=body, headers=self.api.a_headers)
        assert resp.status_code < 300, resp.text
        return resp.json()

    async def start(self) -> None:
        project = await self.post("/projects", {"title": "P"})
        sample = await self.post(
            "/samples",
            {
                "project_id": project["id"],
                "code_prefix": "Cu",
                "material_name": "Cu",
                "synthesis_date": "2026-12-14",
            },
        )
        self.sample_id = sample["id"]

    async def presign(self, data: bytes, mime: str = "text/csv") -> str:
        """Upload the bytes without confirming."""
        body = {
            "original_name": "a.bin",
            "content_type": mime,
            "size_bytes": len(data),
            "sample_id": self.sample_id,
        }
        file_id: str = (await self.post("/files/presign", body))["file_id"]
        row = await self.row(file_id)
        await self.api.storage.put_bytes(row.storage_key, data, mime)
        return file_id

    async def upload(self, data: bytes = b"1,2", mime: str = "text/csv") -> str:
        file_id = await self.presign(data, mime)
        await self.post(f"/files/{file_id}/confirm")
        await self.uow.commit()  # runs what was left for after the commit
        return file_id

    async def delete(self, file_id: str) -> None:
        resp = await self.api.client.delete(
            f"{self.base}/files/{file_id}", headers=self.api.a_headers
        )
        assert resp.status_code == 204, resp.text
        await self.uow.commit()

    async def listed(self) -> list[dict[str, Any]]:
        resp = await self.api.client.get(
            f"{self.base}/files?sample_id={self.sample_id}", headers=self.api.a_headers
        )
        assert resp.status_code == 200, resp.text
        items: list[dict[str, Any]] = resp.json()["items"]
        return items

    async def row(self, file_id: str) -> File:
        stmt = (
            select(File).where(File.id == UUID(file_id)).execution_options(populate_existing=True)
        )
        return (await self.session.scalars(stmt)).one()

    async def used(self) -> int:
        stmt = select(Workspace.storage_used_bytes).where(Workspace.id == self.api.a_ws_id)
        return int(await self.session.scalar(stmt) or 0)


@pytest_asyncio.fixture
async def lab(
    api: ApiEnv, session: AsyncSession, uow: UnitOfWork, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[Lab]:
    # Keep the fixture's users when a failed job rolls back.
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

    env = Lab(api, session, uow)

    async def _record(file_id: UUID, redis: object = None) -> None:
        env.queued.append(file_id)

    for module in (processing, cleanup, jobs):
        monkeypatch.setattr(module, "uow", _uow)
    monkeypatch.setattr(tasks, "enqueue_processing", _record)
    await env.start()
    yield env


def _png() -> bytes:
    out = BytesIO()
    Image.new("RGB", (900, 600), "red").save(out, "PNG")
    return out.getvalue()


def _later(**delta: float) -> time_machine.travel:
    return time_machine.travel(datetime.now(UTC) + timedelta(**delta), tick=False)


async def _process(lab: Lab, file_id: str) -> File:
    await processing.process_file(lab.api.storage, UUID(file_id))
    return await lab.row(file_id)


async def _purge_both(lab: Lab) -> tuple[int, int]:
    return (
        await cleanup.purge_abandoned_uploads(lab.api.storage),
        await cleanup.purge_deleted_files(lab.api.storage),
    )


async def test_confirmed_image_gets_checksum_and_preview(lab: Lab) -> None:
    data = _png()
    file_id = await lab.upload(data, "image/png")
    assert lab.queued == [UUID(file_id)]

    row = await _process(lab, file_id)

    assert row.sha256 == hashlib.sha256(data).hexdigest()
    assert row.thumbnail_key == f"{row.storage_key}.thumb.webp"
    assert Image.open(BytesIO(lab.api.storage.objects[row.thumbnail_key])).size == (320, 213)
    [item] = await lab.listed()
    assert item["thumbnail_url"] == f"memory://view/{row.thumbnail_key}"


@pytest.mark.parametrize("mime", ["text/csv", "image/png"])
async def test_no_preview_for_other_or_broken_files(lab: Lab, mime: str) -> None:
    file_id = await lab.upload(b"not a picture", mime)

    row = await _process(lab, file_id)

    assert row.sha256 == hashlib.sha256(b"not a picture").hexdigest()
    assert row.thumbnail_key is None
    assert [item["thumbnail_url"] for item in await lab.listed()] == [None]


async def test_processing_skips_what_it_should_not_touch(lab: Lab) -> None:
    pending = await lab.presign(b"abc")
    gone = await lab.upload()
    lab.api.storage.objects.clear()

    assert (await _process(lab, pending)).sha256 is None
    assert (await _process(lab, gone)).sha256 is None


async def test_unconfirmed_upload_is_removed_after_a_day(lab: Lab) -> None:
    file_id = await lab.presign(b"abc")

    with _later(hours=23):
        assert await _purge_both(lab) == (0, 0)
    assert len(lab.api.storage.objects) == 1

    with _later(hours=25):
        assert await _purge_both(lab) == (1, 0)
        assert await _purge_both(lab) == (0, 0)

    row = await lab.row(file_id)
    assert lab.api.storage.objects == {}
    assert (row.status, row.purged_at is not None) == ("deleted", True)
    assert await lab.used() == 0


async def test_files_in_use_survive_any_amount_of_time(lab: Lab) -> None:
    attached = await lab.upload(_png(), "image/png")
    await _process(lab, attached)
    inbox = await lab.upload(b"inbox")
    row = await lab.row(inbox)
    row.sample_id = None  # as a file sent to the bot, not yet attached
    await lab.session.commit()
    deleted = await lab.upload(b"going away")
    await lab.delete(deleted)
    before = dict(lab.api.storage.objects)
    used = await lab.used()

    with _later(days=365):
        assert await _purge_both(lab) == (0, 1)

    assert set(before) - set(lab.api.storage.objects) == {(await lab.row(deleted)).storage_key}
    for file_id in (attached, inbox):
        row = await lab.row(file_id)
        assert (row.status, row.deleted_at, row.purged_at) == ("ready", None, None)
    assert await lab.used() == used


async def test_deleted_file_and_preview_are_removed_after_a_week(lab: Lab) -> None:
    file_id = await lab.upload(_png(), "image/png")
    await _process(lab, file_id)
    await lab.delete(file_id)
    assert len(lab.api.storage.objects) == 2

    with _later(days=6):
        assert await _purge_both(lab) == (0, 0)
    assert len(lab.api.storage.objects) == 2

    with _later(days=8):
        assert await _purge_both(lab) == (0, 1)
        assert await _purge_both(lab) == (0, 0)
    assert lab.api.storage.objects == {}
    assert (await lab.row(file_id)).purged_at is not None


async def test_a_failed_removal_is_tried_again(lab: Lab, monkeypatch: pytest.MonkeyPatch) -> None:
    first, second = await lab.upload(b"one"), await lab.upload(b"two")
    await lab.delete(first)
    await lab.delete(second)
    broken = (await lab.row(first)).storage_key
    real_delete = lab.api.storage.delete

    async def _delete(key: str) -> None:
        if key == broken:
            raise OSError("store is down")
        await real_delete(key)

    monkeypatch.setattr(lab.api.storage, "delete", _delete)
    with _later(days=8):
        assert await cleanup.purge_deleted_files(lab.api.storage) == 1
        assert (await lab.row(first)).purged_at is None
        monkeypatch.setattr(lab.api.storage, "delete", real_delete)
        assert await cleanup.purge_deleted_files(lab.api.storage) == 1
    assert lab.api.storage.objects == {}


async def test_lost_jobs_are_queued_again(lab: Lab) -> None:
    done = await lab.upload(b"done")
    await _process(lab, done)
    missed = await lab.upload(b"missed")
    await lab.presign(b"pending")
    lab.queued.clear()

    await jobs.requeue_unprocessed({"redis": None})
    assert lab.queued == []  # its own job may still be running

    with _later(minutes=11):
        await jobs.requeue_unprocessed({"redis": None})
    assert lab.queued == [UUID(missed)]


async def test_a_queue_that_is_down_does_not_fail_the_caller(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Down:
        async def enqueue_job(self, *args: object, **kwargs: object) -> None:
            raise ConnectionError

    await tasks.enqueue_processing(UUID(int=1), Down())  # type: ignore[arg-type]
