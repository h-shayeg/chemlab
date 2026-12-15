import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass
from uuid import UUID

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.context import Role
from app.core.security import create_access_token
from app.core.uow import UnitOfWork, get_uow
from app.main import create_app
from app.modules.lab.models import Project
from app.modules.workspaces import service as workspaces_service
from app.modules.workspaces.models import WorkspaceMember
from app.modules.workspaces.schemas import TelegramUserIn


async def _noop_hit(key: str, limit: int, window_seconds: int = 60) -> None:
    return None


@dataclass(frozen=True)
class _TestEnv:
    app: FastAPI
    a_user_id: UUID
    a_ws_id: UUID
    a_headers: dict[str, str]
    b_user_id: UUID
    b_ws_id: UUID
    b_headers: dict[str, str]


async def _setup_env(uow: UnitOfWork, monkeypatch: pytest.MonkeyPatch) -> _TestEnv:
    monkeypatch.setattr("app.core.ratelimit.hit", _noop_hit)
    monkeypatch.setattr(get_settings(), "required_channel_id", "")

    a_sign_in = await workspaces_service.sign_in(
        uow,
        TelegramUserIn(telegram_id=910101, first_name="Alice", username="alice_lab"),
    )
    b_sign_in = await workspaces_service.sign_in(
        uow,
        TelegramUserIn(telegram_id=910102, first_name="Bob", username="bob_lab"),
    )
    token_a, _ = create_access_token(a_sign_in.user.id, a_sign_in.user.telegram_id)
    token_b, _ = create_access_token(b_sign_in.user.id, b_sign_in.user.telegram_id)

    app = create_app()

    async def _override_get_uow() -> AsyncIterator[UnitOfWork]:
        yield uow

    app.dependency_overrides[get_uow] = _override_get_uow

    return _TestEnv(
        app=app,
        a_user_id=a_sign_in.user.id,
        a_ws_id=a_sign_in.workspaces[0].id,
        a_headers={"Authorization": f"Bearer {token_a}"},
        b_user_id=b_sign_in.user.id,
        b_ws_id=b_sign_in.workspaces[0].id,
        b_headers={"Authorization": f"Bearer {token_b}"},
    )


@pytest.mark.asyncio
async def test_projects_crud_and_pagination(
    uow: UnitOfWork,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = await _setup_env(uow, monkeypatch)
    base = f"/api/v1/w/{env.a_ws_id}/projects"

    async with AsyncClient(transport=ASGITransport(app=env.app), base_url="http://test") as client:
        bad_empty = await client.post(base, json={"title": ""}, headers=env.a_headers)
        assert bad_empty.status_code == 422
        bad_spaces = await client.post(base, json={"title": "   "}, headers=env.a_headers)
        assert bad_spaces.status_code == 422

        r1 = await client.post(
            base,
            json={"title": "  Project 1  ", "description": "Initial"},
            headers=env.a_headers,
        )
        assert r1.status_code == 201
        p1 = r1.json()
        assert p1["title"] == "Project 1"
        assert p1["description"] == "Initial"
        assert p1["status"] == "active"
        assert p1["created_by"] == str(env.a_user_id)

        listed = await client.get(base, headers=env.a_headers)
        assert listed.status_code == 200
        assert [item["id"] for item in listed.json()["items"]] == [p1["id"]]

        await asyncio.sleep(0.002)
        r2 = await client.post(base, json={"title": "Project 2"}, headers=env.a_headers)
        assert r2.status_code == 201
        p2 = r2.json()

        await asyncio.sleep(0.002)
        r3 = await client.post(base, json={"title": "Project 3"}, headers=env.a_headers)
        assert r3.status_code == 201
        p3 = r3.json()

        page1 = await client.get(base, params={"limit": 2}, headers=env.a_headers)
        assert page1.status_code == 200
        body1 = page1.json()
        assert [item["id"] for item in body1["items"]] == [p3["id"], p2["id"]]
        assert isinstance(body1["next_cursor"], str) and body1["next_cursor"]

        page2 = await client.get(
            base,
            params={"limit": 2, "cursor": body1["next_cursor"]},
            headers=env.a_headers,
        )
        assert page2.status_code == 200
        body2 = page2.json()
        assert [item["id"] for item in body2["items"]] == [p1["id"]]
        assert body2["next_cursor"] is None

        bad_cursor = await client.get(
            base,
            params={"cursor": "not-a-valid-cursor!!!"},
            headers=env.a_headers,
        )
        assert bad_cursor.status_code == 400
        assert "BAD_REQUEST" in bad_cursor.text

        got = await client.get(f"{base}/{p1['id']}", headers=env.a_headers)
        assert got.status_code == 200
        assert got.json()["id"] == p1["id"]

        patched = await client.patch(
            f"{base}/{p1['id']}",
            json={"title": "Project 1 Updated"},
            headers=env.a_headers,
        )
        assert patched.status_code == 200
        assert patched.json()["title"] == "Project 1 Updated"
        assert patched.json()["description"] == "Initial"
        assert patched.json()["status"] == "active"

        archived = await client.patch(
            f"{base}/{p1['id']}",
            json={"status": "archived"},
            headers=env.a_headers,
        )
        assert archived.status_code == 200
        assert archived.json()["status"] == "archived"

        filtered = await client.get(base, params={"status": "archived"}, headers=env.a_headers)
        assert filtered.status_code == 200
        assert [item["id"] for item in filtered.json()["items"]] == [p1["id"]]


@pytest.mark.asyncio
async def test_projects_isolation_and_roles(
    session: AsyncSession,
    uow: UnitOfWork,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = await _setup_env(uow, monkeypatch)
    base_a = f"/api/v1/w/{env.a_ws_id}/projects"
    base_b = f"/api/v1/w/{env.b_ws_id}/projects"

    async with AsyncClient(transport=ASGITransport(app=env.app), base_url="http://test") as client:
        created = await client.post(base_a, json={"title": "Private"}, headers=env.a_headers)
        assert created.status_code == 201
        project_id = created.json()["id"]

        other_ws = await client.get(base_a, headers=env.b_headers)
        assert other_ws.status_code == 404
        assert "NOT_FOUND" in other_ws.text

        cross_id = await client.get(f"{base_b}/{project_id}", headers=env.b_headers)
        assert cross_id.status_code == 404
        assert "NOT_FOUND" in cross_id.text

        membership = WorkspaceMember(
            workspace_id=env.a_ws_id,
            user_id=env.b_user_id,
            role=Role.viewer.value,
        )
        session.add(membership)
        await session.flush()

        viewer_list = await client.get(base_a, headers=env.b_headers)
        assert viewer_list.status_code == 200
        assert [item["id"] for item in viewer_list.json()["items"]] == [project_id]

        viewer_post = await client.post(base_a, json={"title": "Denied"}, headers=env.b_headers)
        assert viewer_post.status_code == 403
        assert "FORBIDDEN" in viewer_post.text

        membership.role = Role.member.value
        await session.flush()

        member_post = await client.post(base_a, json={"title": "Allowed"}, headers=env.b_headers)
        assert member_post.status_code == 201
        member_project_id = member_post.json()["id"]

        member_delete = await client.delete(
            f"{base_a}/{member_project_id}",
            headers=env.b_headers,
        )
        assert member_delete.status_code == 403
        assert "FORBIDDEN" in member_delete.text


@pytest.mark.asyncio
async def test_projects_soft_delete(
    session: AsyncSession,
    uow: UnitOfWork,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    env = await _setup_env(uow, monkeypatch)
    base = f"/api/v1/w/{env.a_ws_id}/projects"

    async with AsyncClient(transport=ASGITransport(app=env.app), base_url="http://test") as client:
        created = await client.post(base, json={"title": "Disposable"}, headers=env.a_headers)
        assert created.status_code == 201
        project_id = created.json()["id"]

        deleted = await client.delete(f"{base}/{project_id}", headers=env.a_headers)
        assert deleted.status_code == 204
        assert deleted.content == b""

        got = await client.get(f"{base}/{project_id}", headers=env.a_headers)
        assert got.status_code == 404
        assert "NOT_FOUND" in got.text

        listed = await client.get(base, headers=env.a_headers)
        assert listed.status_code == 200
        assert listed.json()["items"] == []

        row = await session.get(Project, UUID(project_id))
        assert row is not None
        assert row.deleted_at is not None
