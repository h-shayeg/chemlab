from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from io import BytesIO
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
import pytest_asyncio
from arq import Retry
from docx import Document
from sqlalchemy import select, update

from app.core.context import Role
from app.core.uow import UnitOfWork
from app.jobs import reports as jobs
from app.modules.billing import entitlements
from app.modules.reports import tasks, worker
from app.modules.reports.models import ReportJob
from app.modules.storage.models import File
from app.modules.workspaces.models import Workspace

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from tests.integration.conftest import ApiEnv


class Lab:
    def __init__(self, api: ApiEnv, session: AsyncSession, uow: UnitOfWork) -> None:
        self.api = api
        self.session = session
        self.uow = uow
        self.queued: list[UUID] = []

    def url(self, path: str, ws_id: UUID | None = None) -> str:
        return f"/api/v1/w/{ws_id or self.api.a_ws_id}{path}"

    async def post(self, path: str, body: dict[str, Any]) -> Any:
        resp = await self.api.client.post(self.url(path), json=body, headers=self.api.a_headers)
        assert resp.status_code < 300, resp.text
        return resp.json()

    async def project(self, title: str = "پروژه مس") -> str:
        project_id: str = (await self.post("/projects", {"title": title}))["id"]
        return project_id

    async def sample(self, project_id: str, material: str) -> str:
        body = {
            "project_id": project_id,
            "code_prefix": "Cu",
            "material_name": material,
            "synthesis_date": "2026-12-14",
        }
        sample_id: str = (await self.post("/samples", body))["id"]
        return sample_id

    async def run_of(self, sample_id: str, instrument: str) -> str:
        body = {
            "sample_id": sample_id,
            "test_type_code": "FTIR",
            "run_at": "2026-12-20T10:00:00Z",
            "instrument": instrument,
            "metadata": {"scans": 16},
        }
        run_id: str = (await self.post("/runs", body))["id"]
        return run_id

    async def ask(self, scope_id: str, scope_type: str = "project", fmt: str = "docx") -> Any:
        resp = await self.api.client.post(
            self.url("/reports"),
            json={"scope_type": scope_type, "scope_id": scope_id, "format": fmt},
            headers=self.api.a_headers,
        )
        await self.uow.commit()  # runs what was left for after the commit
        return resp

    async def report(self, report_id: str) -> Any:
        resp = await self.api.client.get(
            self.url(f"/reports/{report_id}"), headers=self.api.a_headers
        )
        assert resp.status_code == 200, resp.text
        return resp.json()

    async def listed(self, scope_id: str, scope_type: str = "project") -> Any:
        resp = await self.api.client.get(
            self.url(f"/reports?scope_type={scope_type}&scope_id={scope_id}"),
            headers=self.api.a_headers,
        )
        assert resp.status_code == 200, resp.text
        return resp.json()

    async def build(self, report_id: str, attempt: int = 1) -> None:
        await jobs.build_report({"job_try": attempt}, report_id)

    async def text(self, file_id: str) -> str:
        """Every table cell of the finished file."""
        file = await self.session.get(File, UUID(file_id))
        assert file is not None
        document = Document(BytesIO(self.api.storage.objects[file.storage_key]))
        return "\n".join(c.text for t in document.tables for r in t.rows for c in r.cells)

    async def used(self) -> int:
        stmt = select(Workspace.storage_used_bytes).where(Workspace.id == self.api.a_ws_id)
        return int(await self.session.scalar(stmt) or 0)


@pytest_asyncio.fixture
async def lab(
    api: ApiEnv, session: AsyncSession, uow: UnitOfWork, monkeypatch: pytest.MonkeyPatch
) -> Lab:
    room = Lab(api, session, uow)

    @asynccontextmanager
    async def test_uow() -> AsyncIterator[UnitOfWork]:
        yield uow
        await uow.commit()

    async def enqueue(job_id: UUID, redis: object = None) -> None:
        room.queued.append(job_id)

    monkeypatch.setattr(worker, "uow", test_uow)
    monkeypatch.setattr(tasks, "enqueue_report", enqueue)
    monkeypatch.setattr(jobs, "get_storage", lambda: api.storage)
    return room


async def test_project_report_lists_its_samples_and_runs(lab: Lab) -> None:
    project_id = await lab.project()
    first = await lab.sample(project_id, "اکسید مس")
    second = await lab.sample(project_id, "اکسید روی")
    await lab.run_of(first, "Bruker")
    await lab.run_of(second, "Perkin")
    await lab.sample(await lab.project("دیگر"), "ماده بیگانه")

    resp = await lab.ask(project_id)
    assert resp.status_code == 202, resp.text
    job = resp.json()
    assert (job["status"], job["download_url"]) == ("queued", None)
    assert lab.queued == [UUID(job["id"])]

    await lab.build(job["id"])

    done = await lab.report(job["id"])
    assert (done["status"], done["error"]) == ("done", None)
    assert done["download_url"].startswith("memory://get/")
    text = await lab.text(done["file_id"])
    for expected in ("اکسید مس", "اکسید روی", "Bruker", "Perkin", "تعداد اسکن\u200f: 16"):
        assert expected in text
    assert "ماده بیگانه" not in text

    file = await lab.session.get(File, UUID(done["file_id"]))
    assert file is not None
    assert (file.kind, file.source, file.status) == ("report", "report", "ready")
    assert await lab.used() == file.size_bytes

    # Not an Inbox file, although it belongs to no sample.
    inbox = await lab.api.client.get(lab.url("/inbox"), headers=lab.api.a_headers)
    assert inbox.json()["items"] == []
    assigned = await lab.api.client.post(
        lab.url(f"/files/{file.id}/assign"), json={"sample_id": first}, headers=lab.api.a_headers
    )
    assert assigned.status_code == 404

    # A job delivered twice changes nothing.
    await lab.build(job["id"])
    assert await lab.used() == file.size_bytes


async def test_narrower_scopes(lab: Lab) -> None:
    project_id = await lab.project()
    first = await lab.sample(project_id, "اکسید مس")
    second = await lab.sample(project_id, "اکسید روی")
    run_id = await lab.run_of(first, "Bruker")
    await lab.run_of(first, "Nicolet")
    await lab.run_of(second, "Perkin")

    for scope_type, scope_id, present, absent in (
        ("sample", first, ("Bruker", "Nicolet"), ("Perkin", "اکسید روی")),
        ("run", run_id, ("Bruker",), ("Nicolet", "Perkin")),
    ):
        job = (await lab.ask(scope_id, scope_type)).json()
        await lab.build(job["id"])
        text = await lab.text((await lab.report(job["id"]))["file_id"])
        assert all(word in text for word in present)
        assert not any(word in text for word in absent)


async def test_asking_twice_returns_the_same_job_and_the_queue_is_limited(lab: Lab) -> None:
    projects = [await lab.project(f"P{n}") for n in range(4)]
    ids = [(await lab.ask(projects[0])).json()["id"] for _ in range(2)]
    assert ids[0] == ids[1]
    assert len(lab.queued) == 1

    for project_id in projects[1:3]:
        assert (await lab.ask(project_id)).status_code == 202
    assert (await lab.ask(projects[3])).status_code == 429


async def test_other_workspaces_and_viewers(lab: Lab) -> None:
    project_id = await lab.project()
    job = (await lab.ask(project_id)).json()
    api = lab.api

    # Bob, in Bob's own workspace, cannot name Alice's project or job.
    theirs = lab.url("/reports", api.b_ws_id)
    body = {"scope_type": "project", "scope_id": project_id}
    resp = await api.client.post(theirs, json=body, headers=api.b_headers)
    assert resp.status_code == 404
    resp = await api.client.get(f"{theirs}/{job['id']}", headers=api.b_headers)
    assert resp.status_code == 404

    await api.add_member(api.a_ws_id, api.b_user_id, Role.viewer)
    resp = await api.client.post(lab.url("/reports"), json=body, headers=api.b_headers)
    assert resp.status_code == 403
    resp = await api.client.get(lab.url(f"/reports/{job['id']}"), headers=api.b_headers)
    assert resp.status_code == 200


async def test_deleted_project_fails_without_retry(lab: Lab) -> None:
    project_id = await lab.project()
    job = (await lab.ask(project_id)).json()
    resp = await lab.api.client.delete(
        lab.url(f"/projects/{project_id}"), headers=lab.api.a_headers
    )
    assert resp.status_code == 204, resp.text

    await lab.build(job["id"])

    failed = await lab.report(job["id"])
    assert (failed["status"], failed["error"]) == ("failed", "not_found")


async def test_full_storage(lab: Lab) -> None:
    await entitlements.set_override(
        lab.uow, lab.api.a_ws_id, entitlements.STORAGE_QUOTA_BYTES, 10, reason="test"
    )
    job = (await lab.ask(await lab.project())).json()

    await lab.build(job["id"])

    failed = await lab.report(job["id"])
    assert (failed["status"], failed["error"]) == ("failed", "storage_full")
    assert lab.api.storage.objects == {}
    assert await lab.used() == 0


async def test_store_failure_is_retried_then_recorded(
    lab: Lab, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def broken(*args: object) -> None:
        raise OSError("store is down")

    monkeypatch.setattr(lab.api.storage, "put_bytes", broken)
    job = (await lab.ask(await lab.project())).json()

    with pytest.raises(Retry):
        await lab.build(job["id"], attempt=1)
    assert (await lab.report(job["id"]))["status"] == "running"

    await lab.build(job["id"], attempt=jobs.MAX_TRIES)
    failed = await lab.report(job["id"])
    assert (failed["status"], failed["error"]) == ("failed", "internal")


async def test_sweep_requeues_waiting_jobs_and_fails_dead_ones(lab: Lab) -> None:
    waiting = (await lab.ask(await lab.project("A"))).json()["id"]
    dead = (await lab.ask(await lab.project("B"))).json()["id"]
    long_ago = datetime.now(UTC) - timedelta(hours=1)
    await lab.session.execute(
        update(ReportJob).where(ReportJob.id == UUID(waiting)).values(created_at=long_ago)
    )
    await lab.session.execute(
        update(ReportJob)
        .where(ReportJob.id == UUID(dead))
        .values(status="running", started_at=long_ago)
    )
    lab.queued.clear()

    await jobs.sweep_reports({"redis": None})
    lab.session.expire_all()

    assert lab.queued == [UUID(waiting)]
    failed = await lab.report(dead)
    assert (failed["status"], failed["error"]) == ("failed", "timeout")


async def test_pdf_report_is_built_listed_and_dropped_once_deleted(lab: Lab) -> None:
    project_id = await lab.project()
    sample_id = await lab.sample(project_id, "اکسید مس")
    word = (await lab.ask(sample_id, "sample")).json()
    job = (await lab.ask(sample_id, "sample", "pdf")).json()
    # The two formats are separate jobs.
    assert job["id"] != word["id"]

    await lab.build(job["id"])

    done = await lab.report(job["id"])
    assert (done["status"], done["format"]) == ("done", "pdf")
    file = await lab.session.get(File, UUID(done["file_id"]))
    assert file is not None
    assert file.mime_type == "application/pdf"
    assert file.original_name.endswith(".pdf")
    assert file.storage_key.endswith("/report.pdf")
    assert lab.api.storage.objects[file.storage_key].startswith(b"%PDF")

    assert [r["id"] for r in await lab.listed(sample_id, "sample")] == [job["id"], word["id"]]
    assert await lab.listed(project_id) == []

    resp = await lab.api.client.delete(
        lab.url(f"/files/{done['file_id']}"), headers=lab.api.a_headers
    )
    assert resp.status_code == 204, resp.text
    assert [r["id"] for r in await lab.listed(sample_id, "sample")] == [word["id"]]


async def test_listing_reports_of_an_unknown_thing_is_not_found(lab: Lab) -> None:
    resp = await lab.api.client.get(
        lab.url(f"/reports?scope_type=project&scope_id={UUID(int=1)}"),
        headers=lab.api.a_headers,
    )
    assert resp.status_code == 404
