from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, TypedDict
from uuid import UUID

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.context import Role
from app.modules.lab.models import Project

if TYPE_CHECKING:
    from tests.integration.conftest import ApiEnv


class ProjectJson(TypedDict):
    id: str
    title: str
    description: str | None
    status: str
    created_by: str


def projects_url(ws_id: UUID) -> str:
    return f"/api/v1/w/{ws_id}/projects"


async def _create_project(
    api: ApiEnv,
    *,
    title: str = "Project",
    description: str | None = None,
    ws_id: UUID | None = None,
    headers: dict[str, str] | None = None,
) -> ProjectJson:
    payload: dict[str, str] = {"title": title}
    if description is not None:
        payload["description"] = description
    resp = await api.client.post(
        projects_url(ws_id or api.a_ws_id),
        json=payload,
        headers=headers if headers is not None else api.a_headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert isinstance(data, dict)
    return {
        "id": str(data["id"]),
        "title": str(data["title"]),
        "description": None if data["description"] is None else str(data["description"]),
        "status": str(data["status"]),
        "created_by": str(data["created_by"]),
    }


async def _not_member(telegram_id: int, refresh: bool = False) -> bool:
    return False


@pytest.mark.asyncio
async def test_create_returns_201_and_trims_title(api: ApiEnv) -> None:
    resp = await api.client.post(
        projects_url(api.a_ws_id),
        json={"title": "  Lab A  "},
        headers=api.a_headers,
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["title"] == "Lab A"
    assert body["status"] == "active"
    assert body["created_by"] == str(api.a_user_id)


@pytest.mark.asyncio
@pytest.mark.parametrize("title", ["", "   ", "a" * 201])
async def test_create_rejects_bad_title(api: ApiEnv, title: str) -> None:
    resp = await api.client.post(
        projects_url(api.a_ws_id),
        json={"title": title},
        headers=api.a_headers,
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_create_rejects_long_description(api: ApiEnv) -> None:
    resp = await api.client.post(
        projects_url(api.a_ws_id),
        json={"title": "Valid", "description": "x" * 2001},
        headers=api.a_headers,
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_list_requires_token(api: ApiEnv) -> None:
    resp = await api.client.get(projects_url(api.a_ws_id))
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "UNAUTHORIZED"


@pytest.mark.asyncio
async def test_list_newest_first(api: ApiEnv) -> None:
    p1 = await _create_project(api, title="P1")
    await asyncio.sleep(0.002)
    p2 = await _create_project(api, title="P2")
    await asyncio.sleep(0.002)
    p3 = await _create_project(api, title="P3")

    resp = await api.client.get(projects_url(api.a_ws_id), headers=api.a_headers)
    assert resp.status_code == 200
    assert [item["id"] for item in resp.json()["items"]] == [p3["id"], p2["id"], p1["id"]]


@pytest.mark.asyncio
async def test_list_pages_with_cursor(api: ApiEnv) -> None:
    p1 = await _create_project(api, title="P1")
    await asyncio.sleep(0.002)
    p2 = await _create_project(api, title="P2")
    await asyncio.sleep(0.002)
    p3 = await _create_project(api, title="P3")

    url = projects_url(api.a_ws_id)
    page1 = await api.client.get(url, params={"limit": 2}, headers=api.a_headers)
    assert page1.status_code == 200
    body1 = page1.json()
    assert len(body1["items"]) == 2
    assert isinstance(body1["next_cursor"], str) and body1["next_cursor"]

    page2 = await api.client.get(
        url,
        params={"limit": 2, "cursor": body1["next_cursor"]},
        headers=api.a_headers,
    )
    assert page2.status_code == 200
    body2 = page2.json()
    assert len(body2["items"]) == 1
    assert body2["next_cursor"] is None

    ids = [item["id"] for item in body1["items"]] + [item["id"] for item in body2["items"]]
    assert len(set(ids)) == 3
    assert ids == [p3["id"], p2["id"], p1["id"]]


@pytest.mark.asyncio
async def test_list_limit_is_clamped(api: ApiEnv) -> None:
    await _create_project(api, title="P1")
    await asyncio.sleep(0.002)
    await _create_project(api, title="P2")

    resp = await api.client.get(
        projects_url(api.a_ws_id),
        params={"limit": 0},
        headers=api.a_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["items"]) == 1
    assert isinstance(body["next_cursor"], str) and body["next_cursor"]


@pytest.mark.asyncio
async def test_list_bad_cursor_is_400(api: ApiEnv) -> None:
    resp = await api.client.get(
        projects_url(api.a_ws_id),
        params={"cursor": "not-a-valid-cursor!!!"},
        headers=api.a_headers,
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "BAD_REQUEST"


@pytest.mark.asyncio
async def test_list_filters_by_status(api: ApiEnv) -> None:
    active = await _create_project(api, title="Active")
    archived = await _create_project(api, title="Archived")
    url = projects_url(api.a_ws_id)

    patch_resp = await api.client.patch(
        f"{url}/{archived['id']}",
        json={"status": "archived"},
        headers=api.a_headers,
    )
    assert patch_resp.status_code == 200

    active_list = await api.client.get(url, params={"status": "active"}, headers=api.a_headers)
    assert active_list.status_code == 200
    assert [item["id"] for item in active_list.json()["items"]] == [active["id"]]

    archived_list = await api.client.get(url, params={"status": "archived"}, headers=api.a_headers)
    assert archived_list.status_code == 200
    assert [item["id"] for item in archived_list.json()["items"]] == [archived["id"]]


@pytest.mark.asyncio
async def test_get_one(api: ApiEnv) -> None:
    project = await _create_project(api, title="Single")
    resp = await api.client.get(
        f"{projects_url(api.a_ws_id)}/{project['id']}",
        headers=api.a_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["id"] == project["id"]


@pytest.mark.asyncio
async def test_get_bad_uuid_is_422(api: ApiEnv) -> None:
    resp = await api.client.get(
        f"{projects_url(api.a_ws_id)}/not-a-uuid",
        headers=api.a_headers,
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_patch_only_sent_fields(api: ApiEnv) -> None:
    project = await _create_project(api, title="Original", description="Keep me")
    resp = await api.client.patch(
        f"{projects_url(api.a_ws_id)}/{project['id']}",
        json={"title": "Updated"},
        headers=api.a_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["title"] == "Updated"
    assert body["description"] == "Keep me"
    assert body["status"] == "active"


@pytest.mark.asyncio
async def test_patch_empty_body_changes_nothing(api: ApiEnv) -> None:
    project = await _create_project(api, title="Stable", description="Unchanged")
    resp = await api.client.patch(
        f"{projects_url(api.a_ws_id)}/{project['id']}",
        json={},
        headers=api.a_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["title"] == "Stable"
    assert body["description"] == "Unchanged"
    assert body["status"] == "active"


@pytest.mark.asyncio
async def test_patch_bad_status_is_422(api: ApiEnv) -> None:
    project = await _create_project(api, title="Status Test")
    resp = await api.client.patch(
        f"{projects_url(api.a_ws_id)}/{project['id']}",
        json={"status": "deleted"},
        headers=api.a_headers,
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_other_workspace_is_404(api: ApiEnv) -> None:
    await _create_project(api, title="Private")
    resp = await api.client.get(projects_url(api.a_ws_id), headers=api.b_headers)
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.asyncio
async def test_cross_workspace_id_is_404(api: ApiEnv) -> None:
    project = await _create_project(api, title="Private", description="Intact")
    target = f"{projects_url(api.b_ws_id)}/{project['id']}"

    get_resp = await api.client.get(target, headers=api.b_headers)
    assert get_resp.status_code == 404
    assert get_resp.json()["error"]["code"] == "NOT_FOUND"

    patch_resp = await api.client.patch(
        target,
        json={"title": "Hijacked"},
        headers=api.b_headers,
    )
    assert patch_resp.status_code == 404
    assert patch_resp.json()["error"]["code"] == "NOT_FOUND"

    del_resp = await api.client.delete(target, headers=api.b_headers)
    assert del_resp.status_code == 404
    assert del_resp.json()["error"]["code"] == "NOT_FOUND"

    check = await api.client.get(
        f"{projects_url(api.a_ws_id)}/{project['id']}",
        headers=api.a_headers,
    )
    assert check.status_code == 200
    body = check.json()
    assert body["title"] == "Private"
    assert body["description"] == "Intact"
    assert body["status"] == "active"


@pytest.mark.asyncio
async def test_viewer_can_read_not_write(api: ApiEnv) -> None:
    project = await _create_project(api, title="Shared")
    await api.add_member(api.a_ws_id, api.b_user_id, Role.viewer)
    url = projects_url(api.a_ws_id)

    listed = await api.client.get(url, headers=api.b_headers)
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()["items"]] == [project["id"]]

    got = await api.client.get(f"{url}/{project['id']}", headers=api.b_headers)
    assert got.status_code == 200
    assert got.json()["id"] == project["id"]

    posted = await api.client.post(url, json={"title": "Denied"}, headers=api.b_headers)
    assert posted.status_code == 403
    assert posted.json()["error"]["code"] == "FORBIDDEN"

    patched = await api.client.patch(
        f"{url}/{project['id']}",
        json={"title": "Denied"},
        headers=api.b_headers,
    )
    assert patched.status_code == 403
    assert patched.json()["error"]["code"] == "FORBIDDEN"


@pytest.mark.asyncio
async def test_member_can_write_not_delete(api: ApiEnv) -> None:
    await api.add_member(api.a_ws_id, api.b_user_id, Role.member)
    url = projects_url(api.a_ws_id)

    created = await api.client.post(
        url,
        json={"title": "Member Project"},
        headers=api.b_headers,
    )
    assert created.status_code == 201
    body = created.json()
    assert body["created_by"] == str(api.b_user_id)

    deleted = await api.client.delete(f"{url}/{body['id']}", headers=api.b_headers)
    assert deleted.status_code == 403
    assert deleted.json()["error"]["code"] == "FORBIDDEN"


@pytest.mark.asyncio
async def test_admin_can_delete(api: ApiEnv) -> None:
    project = await _create_project(api, title="Removable")
    await api.add_member(api.a_ws_id, api.b_user_id, Role.admin)

    resp = await api.client.delete(
        f"{projects_url(api.a_ws_id)}/{project['id']}",
        headers=api.b_headers,
    )
    assert resp.status_code == 204
    assert resp.content == b""


@pytest.mark.asyncio
async def test_soft_delete_hides_but_keeps_row(
    api: ApiEnv,
    session: AsyncSession,
) -> None:
    project = await _create_project(api, title="Disposable")
    url = projects_url(api.a_ws_id)

    deleted = await api.client.delete(f"{url}/{project['id']}", headers=api.a_headers)
    assert deleted.status_code == 204
    assert deleted.content == b""

    got = await api.client.get(f"{url}/{project['id']}", headers=api.a_headers)
    assert got.status_code == 404
    assert got.json()["error"]["code"] == "NOT_FOUND"

    listed = await api.client.get(url, headers=api.a_headers)
    assert listed.status_code == 200
    assert listed.json()["items"] == []

    row = await session.get(Project, UUID(project["id"]))
    assert row is not None
    assert row.deleted_at is not None


@pytest.mark.asyncio
async def test_delete_twice_is_404(api: ApiEnv) -> None:
    project = await _create_project(api, title="Once")
    target = f"{projects_url(api.a_ws_id)}/{project['id']}"

    first = await api.client.delete(target, headers=api.a_headers)
    assert first.status_code == 204

    second = await api.client.delete(target, headers=api.a_headers)
    assert second.status_code == 404
    assert second.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.asyncio
async def test_patch_deleted_is_404(api: ApiEnv) -> None:
    project = await _create_project(api, title="Deleted")
    target = f"{projects_url(api.a_ws_id)}/{project['id']}"

    deleted = await api.client.delete(target, headers=api.a_headers)
    assert deleted.status_code == 204

    patched = await api.client.patch(
        target,
        json={"title": "Ghost"},
        headers=api.a_headers,
    )
    assert patched.status_code == 404
    assert patched.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.asyncio
async def test_gate_blocks_when_not_member(
    api: ApiEnv,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "required_channel_id", "-100123")
    monkeypatch.setattr(settings, "channel_url", "https://t.me/test")
    monkeypatch.setattr("app.core.gate.is_member", _not_member)

    resp = await api.client.get(projects_url(api.a_ws_id), headers=api.a_headers)
    assert resp.status_code == 403
    error = resp.json()["error"]
    assert error["code"] == "GATE_REQUIRED"
    assert error["channel_url"] == "https://t.me/test"
