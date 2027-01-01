from __future__ import annotations

from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest

from app.modules.storage import preview, processing, tasks
from tests.integration.test_file_processing import Lab, lab

if TYPE_CHECKING:
    from app.modules.storage.provider import InMemoryStorageProvider

__all__ = ["lab"]

XY = "\n".join(f"{10 + i} {i * i}" for i in range(20)).encode()


class Queue:
    """Records what the app asks for, and runs it like the worker would."""

    def __init__(self, lab: Lab, monkeypatch: pytest.MonkeyPatch) -> None:
        self.lab = lab
        self.jobs: list[tuple[UUID, str]] = []

        async def _record(file_id: UUID, test_type_code: str) -> None:
            self.jobs.append((file_id, test_type_code))

        monkeypatch.setattr(tasks, "enqueue_preview", _record)
        # The lab fixture has already replaced the unit of work of this module.
        monkeypatch.setattr(preview, "uow", processing.uow)

    async def run(self) -> None:
        storage: InMemoryStorageProvider = self.lab.api.storage
        while self.jobs:
            await preview.build_preview(storage, *self.jobs.pop())


@pytest.fixture
def queue(lab: Lab, monkeypatch: pytest.MonkeyPatch) -> Queue:
    return Queue(lab, monkeypatch)


async def _file(lab: Lab, data: bytes = XY, name: str = "scan.xy", code: str = "XRD") -> str:
    run = await lab.post(
        "/runs",
        {"sample_id": lab.sample_id, "test_type_code": code, "run_at": "2026-12-20T10:00:00Z"},
    )
    body = {
        "original_name": name,
        "content_type": "text/plain",
        "size_bytes": len(data),
        "test_run_id": run["id"],
    }
    file_id: str = (await lab.post("/files/presign", body))["file_id"]
    await lab.api.storage.put_bytes((await lab.row(file_id)).storage_key, data, "text/plain")
    await lab.post(f"/files/{file_id}/confirm")
    await lab.uow.commit()
    return file_id


async def _get(lab: Lab, file_id: str) -> Any:
    resp = await lab.api.client.get(
        f"{lab.base}/files/{file_id}/preview", headers=lab.api.a_headers
    )
    assert resp.status_code == 200, resp.text
    await lab.uow.commit()  # runs what was left for after the commit
    return resp.json()


async def test_xrd_file_becomes_preview_json(lab: Lab, queue: Queue) -> None:
    file_id = await _file(lab)

    assert (await _get(lab, file_id))["status"] == "pending"
    assert queue.jobs == [(UUID(file_id), "XRD")]
    await queue.run()
    body = await _get(lab, file_id)

    assert body["status"] == "ready"
    assert body["data"]["x"] == [10 + i for i in range(20)]
    assert body["data"]["y"] == [i * i for i in range(20)]
    assert body["data"]["x_label"] == "2θ (°)"
    assert queue.jobs == []  # stored: nothing more to build


async def test_a_broken_file_is_parsed_once(lab: Lab, queue: Queue) -> None:
    file_id = await _file(lab, b"not a spectrum")
    await _get(lab, file_id)
    await queue.run()

    assert await _get(lab, file_id) == {
        "status": "failed",
        "error": "not_a_spectrum",
        "data": None,
    }
    assert queue.jobs == []


@pytest.mark.parametrize(("name", "code"), [("scan.raw", "XRD"), ("scan.xy", "SEM")])
async def test_unsupported_files_are_not_queued(
    lab: Lab, queue: Queue, name: str, code: str
) -> None:
    file_id = await _file(lab, XY, name, code)

    assert (await _get(lab, file_id))["error"] == "unsupported_format"
    assert queue.jobs == []


async def test_a_file_on_a_sample_has_no_preview(lab: Lab, queue: Queue) -> None:
    file_id = await lab.upload(XY)

    assert (await _get(lab, file_id))["error"] == "no_test_run"


async def test_store_outage_does_not_use_up_the_attempts(
    lab: Lab, queue: Queue, monkeypatch: pytest.MonkeyPatch
) -> None:
    file_id = await _file(lab)

    def _down(key: str) -> None:
        raise OSError("store is down")

    with monkeypatch.context() as patch:
        patch.setattr(lab.api.storage, "iter_chunks", _down)
        with pytest.raises(OSError, match="down"):
            await preview.build_preview(lab.api.storage, UUID(file_id), "XRD")

    assert (await lab.row(file_id)).preview_tries == 0


async def test_a_file_that_keeps_killing_the_worker_is_given_up(lab: Lab, queue: Queue) -> None:
    file_id = await _file(lab)
    row = await lab.row(file_id)
    row.preview_tries = preview.MAX_BUILDS
    await lab.session.commit()

    assert (await _get(lab, file_id))["status"] == "failed"
    assert queue.jobs == []


async def test_other_workspaces_cannot_see_a_preview(lab: Lab, queue: Queue) -> None:
    file_id = await _file(lab)

    resp = await lab.api.client.get(
        f"/api/v1/w/{lab.api.b_ws_id}/files/{file_id}/preview", headers=lab.api.b_headers
    )

    assert resp.status_code == 404
    assert queue.jobs == []
