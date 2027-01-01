from uuid import UUID

import pytest
from httpx import Response

from app.core import cache
from app.core.config import get_settings
from app.core.uow import UnitOfWork
from app.modules.billing import access, entitlements
from app.modules.workspaces import service
from app.modules.workspaces.schemas import TelegramUserIn
from tests.integration.conftest import ApiEnv

# Alice (the `a` user of the fixture) is the admin, Bob is an ordinary user.
ALICE = 910101
BOB = 910102
MIB = 1024**2


@pytest.fixture(autouse=True)
def _admin(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "admin_telegram_ids", f" {ALICE}, not-a-number ")


async def _users(api: ApiEnv, **params: str | int) -> Response:
    return await api.client.get("/api/v1/admin/users", params=params, headers=api.a_headers)


async def _detail(api: ApiEnv, user_id: UUID) -> Response:
    return await api.client.get(f"/api/v1/admin/users/{user_id}", headers=api.a_headers)


async def _block(api: ApiEnv, user_id: UUID, blocked: bool = True) -> Response:
    return await api.client.put(
        f"/api/v1/admin/users/{user_id}/blocked",
        json={"blocked": blocked},
        headers=api.a_headers,
    )


async def _limits(api: ApiEnv, ws: UUID, **body: int | bool | None) -> Response:
    return await api.client.put(
        f"/api/v1/admin/workspaces/{ws}/limits", json=body, headers=api.a_headers
    )


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", "/api/v1/admin/stats", None),
        ("GET", "/api/v1/admin/users", None),
        ("GET", "/api/v1/admin/users/{user}", None),
        ("PUT", "/api/v1/admin/users/{user}/blocked", {"blocked": True}),
        ("PUT", "/api/v1/admin/workspaces/{ws}/limits", {}),
        ("GET", "/api/v1/admin/settings", None),
        (
            "PUT",
            "/api/v1/admin/settings",
            {
                "storage_quota_bytes": 1,
                "team_members_max": 1,
                "teams_per_user_max": 1,
                "channel_gate_required": True,
            },
        ),
    ],
)
async def test_every_admin_route_refuses_an_ordinary_user(
    api: ApiEnv, method: str, path: str, body: dict[str, object] | None
) -> None:
    url = path.format(user=api.a_user_id, ws=api.a_ws_id)

    response = await api.client.request(method, url, json=body, headers=api.b_headers)

    assert response.status_code == 403, response.text
    assert (await api.client.request(method, url, json=body)).status_code == 401


async def test_me_says_who_is_admin(api: ApiEnv) -> None:
    alice = (await api.client.get("/api/v1/me", headers=api.a_headers)).json()
    bob = (await api.client.get("/api/v1/me", headers=api.b_headers)).json()

    assert alice["user"]["is_platform_admin"] is True
    assert bob["user"]["is_platform_admin"] is False


async def test_stats(api: ApiEnv) -> None:
    await api.client.post(
        f"/api/v1/w/{api.b_ws_id}/projects", json={"title": "x"}, headers=api.b_headers
    )

    body = (await api.client.get("/api/v1/admin/stats", headers=api.a_headers)).json()

    assert body["users"] >= 2
    assert body["active_users_7d"] >= 2
    assert body["projects"] >= 1


@pytest.mark.parametrize("query", ["bob_lab", "@BOB_LAB", "Bob", str(BOB), "۹۱۰۱۰۲"])
async def test_search_finds_a_user(api: ApiEnv, query: str) -> None:
    items = (await _users(api, q=query)).json()["items"]

    assert [item["telegram_id"] for item in items] == [BOB]


async def test_search_takes_wildcards_literally(api: ApiEnv) -> None:
    assert (await _users(api, q="%")).json()["items"] == []


async def test_search_pages_newest_first(api: ApiEnv) -> None:
    first = (await _users(api, q="_lab", limit=1)).json()
    second = (await _users(api, q="_lab", limit=1, cursor=first["next_cursor"])).json()

    seen = [first["items"][0]["telegram_id"], second["items"][0]["telegram_id"]]
    assert seen == [BOB, ALICE]
    assert second["next_cursor"] is None


async def test_user_detail(api: ApiEnv) -> None:
    body = (await _detail(api, api.b_user_id)).json()

    assert body["user"]["username"] == "bob_lab"
    assert body["invited_count"] == 0
    [workspace] = body["workspaces"]
    assert workspace["id"] == str(api.b_ws_id)
    assert workspace["member_count"] == 1
    assert workspace["storage_quota_bytes"] == 500 * MIB
    assert workspace["storage_quota_override_bytes"] is None
    assert workspace["channel_gate_exempt"] is False


async def test_unknown_user_is_404(api: ApiEnv) -> None:
    assert (await _detail(api, api.a_ws_id)).status_code == 404


async def test_blocking_stops_an_open_session_and_unblocking_restores_it(api: ApiEnv) -> None:
    url = f"/api/v1/w/{api.b_ws_id}/projects"
    assert (await _block(api, api.b_user_id)).status_code == 204

    assert (await api.client.get(url, headers=api.b_headers)).status_code == 403
    assert (await api.client.get("/api/v1/me", headers=api.b_headers)).status_code == 403

    assert (await _block(api, api.b_user_id, False)).status_code == 204
    assert (await api.client.get(url, headers=api.b_headers)).status_code == 200


async def test_blocking_cancels_the_users_unused_invites(
    api: ApiEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "telegram_bot_username", "TestLabBot")
    team = (
        await api.client.post("/api/v1/workspaces", json={"name": "t"}, headers=api.b_headers)
    ).json()["id"]
    created = await api.client.post(
        f"/api/v1/w/{team}/invites", json={"role": "member"}, headers=api.b_headers
    )
    token = created.json()["link"].split("inv_", 1)[1]

    await _block(api, api.b_user_id)

    accepted = await api.client.post(
        "/api/v1/invites/accept", json={"token": token}, headers=api.a_headers
    )
    assert accepted.status_code == 404


async def test_an_admin_cannot_be_blocked(api: ApiEnv) -> None:
    assert (await _block(api, api.a_user_id)).status_code == 409


async def test_storage_quota_of_one_workspace(api: ApiEnv) -> None:
    assert (await _limits(api, api.b_ws_id, storage_quota_bytes=2 * MIB)).status_code == 204

    [workspace] = (await _detail(api, api.b_user_id)).json()["workspaces"]
    assert workspace["storage_quota_bytes"] == 2 * MIB
    assert workspace["storage_quota_override_bytes"] == 2 * MIB

    assert (await _limits(api, api.b_ws_id)).status_code == 204
    [workspace] = (await _detail(api, api.b_user_id)).json()["workspaces"]
    assert workspace["storage_quota_bytes"] == 500 * MIB


async def test_negative_quota_is_422(api: ApiEnv) -> None:
    assert (await _limits(api, api.b_ws_id, storage_quota_bytes=-1)).status_code == 422


async def test_limits_of_an_unknown_workspace_are_404(api: ApiEnv) -> None:
    assert (await _limits(api, api.a_user_id)).status_code == 404


async def test_channel_gate_exemption(api: ApiEnv) -> None:
    uow = UnitOfWork(api._session)
    await _limits(api, api.b_ws_id, channel_gate_exempt=True)
    await cache.drop(f"ent:{api.b_ws_id}")

    assert await access.is_gate_exempt(uow, BOB) is True

    await _limits(api, api.b_ws_id)
    await cache.drop(f"ent:{api.b_ws_id}")
    assert await access.is_gate_exempt(uow, BOB) is False


async def test_a_team_cannot_skip_the_channel_lock(api: ApiEnv) -> None:
    team = (
        await api.client.post("/api/v1/workspaces", json={"name": "t"}, headers=api.b_headers)
    ).json()["id"]

    response = await _limits(api, UUID(team), channel_gate_exempt=True)

    assert response.status_code == 400


async def test_settings_change_what_new_workspaces_get(api: ApiEnv) -> None:
    before = (await api.client.get("/api/v1/admin/settings", headers=api.a_headers)).json()
    assert before == {
        "storage_quota_bytes": 500 * MIB,
        "team_members_max": 30,
        "teams_per_user_max": 3,
        "channel_gate_required": True,
        "channel_configured": False,
    }
    new = {
        "storage_quota_bytes": 10 * MIB,
        "team_members_max": 5,
        "teams_per_user_max": 1,
        "channel_gate_required": False,
    }

    saved = await api.client.put("/api/v1/admin/settings", json=new, headers=api.a_headers)
    assert saved.status_code == 204
    # Dropped after commit in the app; this test's transaction never commits.
    await cache.drop("setting:teams.max_owned")

    after = (await api.client.get("/api/v1/admin/settings", headers=api.a_headers)).json()
    assert after == {**new, "channel_configured": False}
    uow = UnitOfWork(api._session)
    carol = await service.sign_in(uow, TelegramUserIn(telegram_id=910103))
    ent = await entitlements.load(uow, carol.workspaces[0].id)
    assert ent.get_int(entitlements.STORAGE_QUOTA_BYTES) == 10 * MIB
