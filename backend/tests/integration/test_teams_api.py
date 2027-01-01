from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from httpx import Response
from sqlalchemy import select, update

from app.core.config import get_settings
from app.core.context import Role
from app.core.dynamic import set_setting
from app.core.uow import UnitOfWork
from app.modules.billing import entitlements
from app.modules.workspaces import service
from app.modules.workspaces.models import WorkspaceInvite
from app.modules.workspaces.schemas import TelegramUserIn
from tests.integration.conftest import ApiEnv


@pytest.fixture(autouse=True)
def _bot_username(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "telegram_bot_username", "TestLabBot")


async def _team(api: ApiEnv, name: str = "Catalysis lab") -> UUID:
    response = await api.client.post(
        "/api/v1/workspaces", json={"name": name}, headers=api.a_headers
    )
    assert response.status_code == 201, response.text
    return UUID(response.json()["id"])


async def _invite(
    api: ApiEnv, ws: UUID, role: str = "member", headers: dict[str, str] | None = None
) -> Response:
    return await api.client.post(
        f"/api/v1/w/{ws}/invites", json={"role": role}, headers=headers or api.a_headers
    )


async def _token(api: ApiEnv, ws: UUID, role: str = "member") -> str:
    response = await _invite(api, ws, role)
    assert response.status_code == 201, response.text
    link = response.json()["link"]
    assert link.startswith("https://t.me/TestLabBot?start=inv_")
    return str(link.split("inv_", 1)[1])


async def _accept(api: ApiEnv, token: str, headers: dict[str, str] | None = None) -> Response:
    return await api.client.post(
        "/api/v1/invites/accept", json={"token": token}, headers=headers or api.b_headers
    )


async def _third_user(api: ApiEnv) -> UUID:
    signed_in = await service.sign_in(
        UnitOfWork(api._session), TelegramUserIn(telegram_id=910103, first_name="Carol")
    )
    return signed_in.user.id


async def test_create_team_makes_the_creator_owner(api: ApiEnv) -> None:
    ws = await _team(api, "  Catalysis lab  ")

    me = (await api.client.get("/api/v1/me", headers=api.a_headers)).json()
    assert [item["kind"] for item in me["workspaces"]] == ["personal", "team"]
    assert me["workspaces"][1] == {
        "id": str(ws),
        "name": "Catalysis lab",
        "kind": "team",
        "role": "owner",
    }


@pytest.mark.parametrize("name", ["", "   ", "x" * 65, "a\u0000b"])
async def test_bad_team_name_is_422(api: ApiEnv, name: str) -> None:
    response = await api.client.post(
        "/api/v1/workspaces", json={"name": name}, headers=api.a_headers
    )

    assert response.status_code == 422


async def test_owned_teams_are_limited_and_the_limit_is_a_setting(api: ApiEnv) -> None:
    for number in range(3):
        await _team(api, f"team {number}")
    refused = await api.client.post(
        "/api/v1/workspaces", json={"name": "one more"}, headers=api.a_headers
    )
    assert refused.status_code == 403
    assert refused.json()["error"]["code"] == "QUOTA_EXCEEDED"

    await set_setting(UnitOfWork(api._session), "teams.max_owned", 4)
    # The cache is dropped after commit, which this test transaction never reaches.
    from app.core import cache

    await cache.drop("setting:teams.max_owned")
    await _team(api, "one more")


async def test_invite_preview_and_accept(api: ApiEnv) -> None:
    ws = await _team(api)
    token = await _token(api, ws, "viewer")

    preview = await api.client.post(
        "/api/v1/invites/preview", json={"token": token}, headers=api.b_headers
    )
    assert preview.json() == {
        "workspace_name": "Catalysis lab",
        "role": "viewer",
        "inviter_name": "Alice",
        "already_member": False,
    }

    accepted = await _accept(api, token)
    assert accepted.status_code == 200
    assert accepted.json() == {
        "id": str(ws),
        "name": "Catalysis lab",
        "kind": "team",
        "role": "viewer",
    }


async def test_viewer_reads_but_cannot_write(api: ApiEnv) -> None:
    ws = await _team(api)
    await _accept(api, await _token(api, ws, "viewer"))

    read = await api.client.get(f"/api/v1/w/{ws}/projects", headers=api.b_headers)
    write = await api.client.post(
        f"/api/v1/w/{ws}/projects", json={"title": "x"}, headers=api.b_headers
    )

    assert read.status_code == 200
    assert write.status_code == 403


async def test_invite_works_once(api: ApiEnv) -> None:
    ws = await _team(api)
    token = await _token(api, ws)
    assert (await _accept(api, token)).status_code == 200
    third = await _third_user(api)
    await api.client.delete(f"/api/v1/w/{ws}/members/{api.b_user_id}", headers=api.a_headers)

    again = await _accept(api, token)

    assert again.status_code == 404
    assert await _role(api, ws, third) is None
    assert await _role(api, ws, api.b_user_id) is None


async def _role(api: ApiEnv, ws: UUID, user_id: UUID) -> str | None:
    members = (await api.client.get(f"/api/v1/w/{ws}/members", headers=api.a_headers)).json()
    return next((m["role"] for m in members["items"] if m["user_id"] == str(user_id)), None)


async def test_member_opening_a_link_does_not_use_it_up(api: ApiEnv) -> None:
    ws = await _team(api)
    token = await _token(api, ws, "viewer")

    own = await _accept(api, token, api.a_headers)

    assert own.json()["role"] == "owner"
    assert (await _accept(api, token)).status_code == 200


async def test_expired_invite_is_404_and_only_a_hash_is_stored(api: ApiEnv) -> None:
    ws = await _team(api)
    token = await _token(api, ws)
    stored = (await api._session.execute(select(WorkspaceInvite.token_hash))).scalar_one()
    assert stored != token and len(stored) == 64
    await api._session.execute(
        update(WorkspaceInvite).values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
    )

    assert (await _accept(api, token)).status_code == 404
    preview = await api.client.post(
        "/api/v1/invites/preview", json={"token": token}, headers=api.b_headers
    )
    assert preview.status_code == 404


async def test_revoked_invite_is_404(api: ApiEnv) -> None:
    ws = await _team(api)
    token = await _token(api, ws)
    pending = (await api.client.get(f"/api/v1/w/{ws}/invites", headers=api.a_headers)).json()
    assert [item["role"] for item in pending] == ["member"]

    revoked = await api.client.delete(
        f"/api/v1/w/{ws}/invites/{pending[0]['id']}", headers=api.a_headers
    )

    assert revoked.status_code == 204
    assert (await _accept(api, token)).status_code == 404


async def test_personal_workspace_cannot_be_shared(api: ApiEnv) -> None:
    invite = await _invite(api, api.a_ws_id)
    rename = await api.client.patch(
        f"/api/v1/w/{api.a_ws_id}", json={"name": "x"}, headers=api.a_headers
    )

    assert invite.status_code == 400
    assert rename.status_code == 400


async def test_full_team_refuses_new_invites_and_joins(api: ApiEnv) -> None:
    ws = await _team(api)
    token = await _token(api, ws)
    await entitlements.set_override(
        UnitOfWork(api._session), ws, entitlements.MEMBERS_MAX, 1, reason="test"
    )
    from app.core import cache

    await cache.drop(f"ent:{ws}")

    assert (await _accept(api, token)).json()["error"]["code"] == "QUOTA_EXCEEDED"
    assert (await _invite(api, ws)).status_code == 403


async def test_strangers_see_nothing(api: ApiEnv) -> None:
    ws = await _team(api)

    members = await api.client.get(f"/api/v1/w/{ws}/members", headers=api.b_headers)
    invite = await _invite(api, ws, headers=api.b_headers)

    assert members.status_code == 404
    assert invite.status_code == 404


@pytest.mark.parametrize("role", [Role.member, Role.viewer])
async def test_only_admins_invite_and_manage(api: ApiEnv, role: Role) -> None:
    ws = await _team(api)
    await api.add_member(ws, api.b_user_id, role)
    third = await _third_user(api)
    await api.add_member(ws, third, Role.viewer)

    assert (await _invite(api, ws, headers=api.b_headers)).status_code == 403
    listed = await api.client.get(f"/api/v1/w/{ws}/invites", headers=api.b_headers)
    assert listed.status_code == 403
    removed = await api.client.delete(f"/api/v1/w/{ws}/members/{third}", headers=api.b_headers)
    assert removed.status_code == 403
    changed = await api.client.patch(
        f"/api/v1/w/{ws}/members/{third}", json={"role": "member"}, headers=api.b_headers
    )
    assert changed.status_code == 403


async def test_admin_manages_members_but_not_admins_or_the_owner(api: ApiEnv) -> None:
    ws = await _team(api)
    await api.add_member(ws, api.b_user_id, Role.admin)
    third = await _third_user(api)
    await api.add_member(ws, third, Role.viewer)
    url = f"/api/v1/w/{ws}/members"
    b = api.b_headers

    ok = await api.client.patch(f"{url}/{third}", json={"role": "member"}, headers=b)
    promote = await api.client.patch(f"{url}/{third}", json={"role": "admin"}, headers=b)
    owner_change = await api.client.patch(
        f"{url}/{api.a_user_id}", json={"role": "viewer"}, headers=b
    )
    owner_remove = await api.client.delete(f"{url}/{api.a_user_id}", headers=b)
    admin_invite = await _invite(api, ws, "admin", headers=b)

    assert ok.status_code == 204
    assert promote.status_code == 403
    assert owner_change.status_code == 403
    assert owner_remove.status_code == 403
    assert admin_invite.status_code == 403
    assert await _role(api, ws, third) == "member"


async def test_nobody_can_be_made_owner(api: ApiEnv) -> None:
    ws = await _team(api)
    await api.add_member(ws, api.b_user_id, Role.admin)

    invite = await _invite(api, ws, "owner")
    change = await api.client.patch(
        f"/api/v1/w/{ws}/members/{api.b_user_id}", json={"role": "owner"}, headers=api.a_headers
    )

    assert invite.status_code == 403
    assert change.status_code == 403


async def test_owner_cannot_leave_but_a_member_can(api: ApiEnv) -> None:
    ws = await _team(api)
    await api.add_member(ws, api.b_user_id, Role.viewer)

    owner = await api.client.delete(
        f"/api/v1/w/{ws}/members/{api.a_user_id}", headers=api.a_headers
    )
    member = await api.client.delete(
        f"/api/v1/w/{ws}/members/{api.b_user_id}", headers=api.b_headers
    )

    assert owner.status_code == 409
    assert member.status_code == 204
    gone = await api.client.get(f"/api/v1/w/{ws}/projects", headers=api.b_headers)
    assert gone.status_code == 404


@pytest.mark.parametrize("action", ["demote", "remove"])
async def test_links_made_by_a_demoted_or_removed_admin_stop_working(
    api: ApiEnv, action: str
) -> None:
    ws = await _team(api)
    await api.add_member(ws, api.b_user_id, Role.admin)
    created = await _invite(api, ws, headers=api.b_headers)
    token = created.json()["link"].split("inv_", 1)[1]
    url = f"/api/v1/w/{ws}/members/{api.b_user_id}"
    if action == "demote":
        await api.client.patch(url, json={"role": "viewer"}, headers=api.a_headers)
    else:
        await api.client.delete(url, headers=api.a_headers)
    third = await _third_user(api)

    preview = await api.client.post(
        "/api/v1/invites/preview", json={"token": token}, headers=api.a_headers
    )
    assert preview.status_code == 404
    assert await _role(api, ws, third) is None
