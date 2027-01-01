from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
import pytest_asyncio
from sqlalchemy import func, select, update

from app.core.config import get_settings
from app.core.context import Role
from app.modules.billing import entitlements
from app.modules.storage.models import File
from app.modules.workspaces.models import Workspace

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.core.uow import UnitOfWork
    from tests.integration.conftest import ApiEnv

QUOTA = 1000


@pytest.fixture(autouse=True)
def _small_max_upload(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "max_upload_bytes", QUOTA)


@pytest_asyncio.fixture(autouse=True)
async def _small_quota(api: ApiEnv, uow: UnitOfWork) -> None:
    await _set_quota(uow, api.a_ws_id, QUOTA)


async def _set_quota(uow: UnitOfWork, ws_id: UUID, quota: int) -> None:
    await entitlements.set_override(
        uow, ws_id, entitlements.STORAGE_QUOTA_BYTES, quota, reason="test"
    )
    await uow.commit()


def _url(api: ApiEnv, path: str = "", ws_id: UUID | None = None) -> str:
    return f"/api/v1/w/{ws_id or api.a_ws_id}/files{path}"


async def _project_and_sample(api: ApiEnv) -> tuple[str, str]:
    base = f"/api/v1/w/{api.a_ws_id}"
    resp = await api.client.post(f"{base}/projects", json={"title": "P"}, headers=api.a_headers)
    assert resp.status_code == 201, resp.text
    project_id = resp.json()["id"]
    resp = await api.client.post(
        f"{base}/samples",
        json={
            "project_id": project_id,
            "code_prefix": "Cu",
            "material_name": "Cu catalyst",
            "synthesis_date": "2026-12-14",
        },
        headers=api.a_headers,
    )
    assert resp.status_code == 201, resp.text
    return project_id, resp.json()["id"]


async def _presign(api: ApiEnv, target: str, size: int, **extra: Any) -> Any:
    body = {"original_name": "طیف 1.csv", "content_type": "text/csv", "size_bytes": size}
    body |= {"sample_id": target} | extra
    return await api.client.post(_url(api, "/presign"), json=body, headers=api.a_headers)


async def _put(api: ApiEnv, session: AsyncSession, file_id: str, size: int) -> None:
    """What the browser does with the upload URL."""
    key = await session.scalar(select(File.storage_key).where(File.id == UUID(file_id)))
    assert key is not None
    await api.storage.put_bytes(key, b"x" * size, "text/csv")


async def _confirm(api: ApiEnv, file_id: str) -> Any:
    return await api.client.post(_url(api, f"/{file_id}/confirm"), headers=api.a_headers)


async def _upload(api: ApiEnv, session: AsyncSession, sample_id: str, size: int) -> str:
    resp = await _presign(api, sample_id, size)
    assert resp.status_code == 201, resp.text
    file_id: str = resp.json()["file_id"]
    await _put(api, session, file_id, size)
    resp = await _confirm(api, file_id)
    assert resp.status_code == 200, resp.text
    return file_id


async def _used(api: ApiEnv, session: AsyncSession) -> int:
    stmt = select(Workspace.storage_used_bytes).where(Workspace.id == api.a_ws_id)
    return (await session.execute(stmt)).scalar_one()


async def test_upload_confirm_list_and_download(api: ApiEnv, session: AsyncSession) -> None:
    _, sample_id = await _project_and_sample(api)
    file_id = await _upload(api, session, sample_id, 300)

    assert await _used(api, session) == 300
    resp = await api.client.get(_url(api, f"?sample_id={sample_id}"), headers=api.a_headers)
    assert [item["id"] for item in resp.json()["items"]] == [file_id]
    assert resp.json()["items"][0]["status"] == "ready"
    resp = await api.client.get(_url(api, f"/{file_id}/download"), headers=api.a_headers)
    assert resp.status_code == 200
    assert resp.json()["url"].startswith(f"memory://get/ws/{api.a_ws_id}/")


async def test_run_file_is_also_listed_under_its_sample(api: ApiEnv, session: AsyncSession) -> None:
    _, sample_id = await _project_and_sample(api)
    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/runs",
        json={"sample_id": sample_id, "test_type_code": "UV_VIS", "run_at": "2026-12-15T10:00:00Z"},
        headers=api.a_headers,
    )
    assert resp.status_code == 201, resp.text
    run_id = resp.json()["id"]
    resp = await _presign(api, sample_id, 10, sample_id=None, test_run_id=run_id)
    assert resp.status_code == 201, resp.text
    await _put(api, session, resp.json()["file_id"], 10)
    body = (await _confirm(api, resp.json()["file_id"])).json()

    assert (body["sample_id"], body["test_run_id"]) == (sample_id, run_id)


async def test_presign_over_quota_is_refused(api: ApiEnv, session: AsyncSession) -> None:
    _, sample_id = await _project_and_sample(api)
    await _upload(api, session, sample_id, 600)

    resp = await _presign(api, sample_id, 401)
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "QUOTA_EXCEEDED"
    assert (await _presign(api, sample_id, 400)).status_code == 201


async def test_pending_upload_holds_its_space_for_an_hour(
    api: ApiEnv, session: AsyncSession
) -> None:
    _, sample_id = await _project_and_sample(api)
    assert (await _presign(api, sample_id, 600)).status_code == 201

    assert (await _presign(api, sample_id, 600)).status_code == 403
    await session.execute(update(File).values(created_at=func.now() - timedelta(hours=2)))
    assert (await _presign(api, sample_id, 600)).status_code == 201


async def test_confirm_checks_quota_again(
    api: ApiEnv, session: AsyncSession, uow: UnitOfWork
) -> None:
    _, sample_id = await _project_and_sample(api)
    file_id = (await _presign(api, sample_id, 600)).json()["file_id"]
    await _put(api, session, file_id, 600)
    await _set_quota(uow, api.a_ws_id, 500)

    resp = await _confirm(api, file_id)

    assert resp.status_code == 403
    assert api.storage.objects == {}
    assert await _used(api, session) == 0


async def test_confirm_without_object_can_be_retried(api: ApiEnv, session: AsyncSession) -> None:
    _, sample_id = await _project_and_sample(api)
    file_id = (await _presign(api, sample_id, 100)).json()["file_id"]

    resp = await _confirm(api, file_id)
    assert resp.status_code == 409
    assert await _used(api, session) == 0

    await _put(api, session, file_id, 100)
    assert (await _confirm(api, file_id)).status_code == 200


async def test_confirm_with_wrong_size_drops_the_object(api: ApiEnv, session: AsyncSession) -> None:
    _, sample_id = await _project_and_sample(api)
    file_id = (await _presign(api, sample_id, 100)).json()["file_id"]
    await _put(api, session, file_id, 101)

    assert (await _confirm(api, file_id)).status_code == 409
    assert api.storage.objects == {}


async def test_confirm_twice_counts_once(api: ApiEnv, session: AsyncSession) -> None:
    _, sample_id = await _project_and_sample(api)
    file_id = await _upload(api, session, sample_id, 100)

    assert (await _confirm(api, file_id)).status_code == 200
    assert await _used(api, session) == 100


async def test_delete_frees_space(api: ApiEnv, session: AsyncSession) -> None:
    _, sample_id = await _project_and_sample(api)
    file_id = await _upload(api, session, sample_id, 900)
    assert (await _presign(api, sample_id, 200)).status_code == 403

    resp = await api.client.delete(_url(api, f"/{file_id}"), headers=api.a_headers)

    assert resp.status_code == 204
    assert await _used(api, session) == 0
    assert (await _presign(api, sample_id, 200)).status_code == 201
    # Kept for the cleanup job, but no longer reachable.
    assert len(api.storage.objects) == 1
    resp = await api.client.get(_url(api, f"/{file_id}/download"), headers=api.a_headers)
    assert resp.status_code == 404
    resp = await api.client.delete(_url(api, f"/{file_id}"), headers=api.a_headers)
    assert resp.status_code == 404
    assert await _used(api, session) == 0


async def test_delete_pending_upload_removes_the_object(
    api: ApiEnv, session: AsyncSession, uow: UnitOfWork
) -> None:
    _, sample_id = await _project_and_sample(api)
    file_id = (await _presign(api, sample_id, 100)).json()["file_id"]
    await _put(api, session, file_id, 100)

    resp = await api.client.delete(_url(api, f"/{file_id}"), headers=api.a_headers)
    assert resp.status_code == 204
    await uow.commit()

    assert api.storage.objects == {}


async def test_another_workspace_sees_nothing(api: ApiEnv, session: AsyncSession) -> None:
    _, sample_id = await _project_and_sample(api)
    file_id = await _upload(api, session, sample_id, 100)

    body = {"original_name": "a.csv", "size_bytes": 1, "sample_id": sample_id}
    url = _url(api, "/presign", api.b_ws_id)
    assert (await api.client.post(url, json=body, headers=api.b_headers)).status_code == 404
    url = _url(api, f"/{file_id}/download", api.b_ws_id)
    assert (await api.client.get(url, headers=api.b_headers)).status_code == 404
    url = _url(api, f"/{file_id}", api.b_ws_id)
    assert (await api.client.delete(url, headers=api.b_headers)).status_code == 404


async def test_roles(api: ApiEnv, session: AsyncSession) -> None:
    _, sample_id = await _project_and_sample(api)
    file_id = await _upload(api, session, sample_id, 100)
    await api.add_member(api.a_ws_id, api.b_user_id, Role.member)

    resp = await api.client.delete(_url(api, f"/{file_id}"), headers=api.b_headers)
    assert resp.status_code == 403  # a member deletes only their own uploads


async def test_archived_project_takes_no_files(api: ApiEnv) -> None:
    project_id, sample_id = await _project_and_sample(api)
    await api.client.patch(
        f"/api/v1/w/{api.a_ws_id}/projects/{project_id}",
        json={"status": "archived"},
        headers=api.a_headers,
    )

    assert (await _presign(api, sample_id, 1)).status_code == 409


@pytest.mark.parametrize(
    "extra",
    [
        {"size_bytes": QUOTA + 1},
        {"size_bytes": 0},
        {"sample_id": None},
        {"original_name": "a\nb"},
        {"content_type": "text"},
    ],
)
async def test_presign_rejects_bad_input(api: ApiEnv, extra: dict[str, Any]) -> None:
    _, sample_id = await _project_and_sample(api)

    assert (await _presign(api, sample_id, 10, **extra)).status_code == 422


async def _bot_file(api: ApiEnv, session: AsyncSession, user_id: UUID, ref: str) -> str:
    """An Inbox file, as the worker saves it."""
    file = File(
        workspace_id=api.a_ws_id,
        kind="other",
        source="bot",
        storage_key=f"ws/{api.a_ws_id}/bot/{ref}/a.csv",
        original_name="a.csv",
        caption="۲ ساعت در ۸۰ درجه",
        mime_type="text/csv",
        size_bytes=10,
        status="ready",
        uploaded_by=user_id,
    )
    session.add(file)
    await session.flush()
    return str(file.id)


def _inbox(api: ApiEnv) -> str:
    return f"/api/v1/w/{api.a_ws_id}/inbox"


async def _inbox_ids(api: ApiEnv, headers: dict[str, str], query: str = "") -> list[str]:
    resp = await api.client.get(_inbox(api) + query, headers=headers)
    assert resp.status_code == 200, resp.text
    return [item["id"] for item in resp.json()["items"]]


async def test_assigned_file_leaves_the_inbox(api: ApiEnv, session: AsyncSession) -> None:
    _, sample_id = await _project_and_sample(api)
    await _upload(api, session, sample_id, 100)  # attached from the start
    file_id = await _bot_file(api, session, api.a_user_id, "1")

    resp = await api.client.get(_inbox(api), headers=api.a_headers)
    [item] = resp.json()["items"]
    assert (item["id"], item["caption"]) == (file_id, "۲ ساعت در ۸۰ درجه")

    assign = _url(api, f"/{file_id}/assign")
    resp = await api.client.post(assign, json={"sample_id": sample_id}, headers=api.a_headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["sample_id"] == sample_id
    assert await _inbox_ids(api, api.a_headers) == []

    resp = await api.client.post(assign, json={"sample_id": sample_id}, headers=api.a_headers)
    assert resp.status_code == 409


async def test_assign_needs_exactly_one_target(api: ApiEnv, session: AsyncSession) -> None:
    file_id = await _bot_file(api, session, api.a_user_id, "1")
    resp = await api.client.post(_url(api, f"/{file_id}/assign"), json={}, headers=api.a_headers)
    assert resp.status_code == 422


async def test_inbox_is_paged_and_private_to_members(api: ApiEnv, session: AsyncSession) -> None:
    mine = await _bot_file(api, session, api.a_user_id, "1")
    theirs = await _bot_file(api, session, api.b_user_id, "2")

    # Another workspace's Inbox is not reachable at all.
    resp = await api.client.get(_inbox(api), headers=api.b_headers)
    assert resp.status_code == 404

    await api.add_member(api.a_ws_id, api.b_user_id, Role.member)
    assert await _inbox_ids(api, api.b_headers) == [theirs]
    assert set(await _inbox_ids(api, api.a_headers)) == {mine, theirs}

    first = await api.client.get(_inbox(api) + "?limit=1", headers=api.a_headers)
    cursor = first.json()["next_cursor"]
    rest = await _inbox_ids(api, api.a_headers, f"?limit=1&cursor={cursor}")
    assert {first.json()["items"][0]["id"], *rest} == {mine, theirs}
