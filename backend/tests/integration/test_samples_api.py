import asyncio
from typing import Any
from uuid import UUID

import pytest

from app.core.context import Role
from tests.integration.conftest import ApiEnv

_BASE32_CHARS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ234567")


async def _create_project(
    api: ApiEnv,
    ws_id: UUID,
    headers: dict[str, str],
    title: str = "CO2RR Catalysts",
) -> str:
    resp = await api.client.post(
        f"/api/v1/w/{ws_id}/projects",
        json={"title": title},
        headers=headers,
    )
    assert resp.status_code == 201
    return str(resp.json()["id"])


def _sample_payload(project_id: str, **overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "project_id": project_id,
        "code_prefix": "Cu",
        "material_name": "Cu2O nanocubes",
        "synthesis_date": "2026-12-14",
    }
    payload.update(overrides)
    return payload


@pytest.mark.asyncio
async def test_create_builds_code_from_prefix_and_date(api: ApiEnv) -> None:
    project_id = await _create_project(api, api.a_ws_id, api.a_headers)

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=_sample_payload(project_id, code_prefix="Cu", synthesis_date="2026-12-14"),
        headers=api.a_headers,
    )

    assert resp.status_code == 201
    body = resp.json()
    assert body["code"] == "Cu-261214-B1"
    assert body["batch_no"] == 1
    assert body["code_prefix"] == "Cu"
    assert body["status"] == "done"


@pytest.mark.asyncio
async def test_qr_token_is_12_base32_chars(api: ApiEnv) -> None:
    project_id = await _create_project(api, api.a_ws_id, api.a_headers)

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=_sample_payload(project_id),
        headers=api.a_headers,
    )

    assert resp.status_code == 201
    token = resp.json()["qr_token"]
    assert len(token) == 12
    assert set(token) <= _BASE32_CHARS


@pytest.mark.asyncio
async def test_second_sample_same_day_gets_b2(api: ApiEnv) -> None:
    project_id = await _create_project(api, api.a_ws_id, api.a_headers)

    first = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=_sample_payload(project_id),
        headers=api.a_headers,
    )
    second = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=_sample_payload(project_id),
        headers=api.a_headers,
    )

    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json()["code"] == "Cu-261214-B2"
    assert second.json()["batch_no"] == 2


@pytest.mark.asyncio
async def test_other_day_or_prefix_starts_at_b1(api: ApiEnv) -> None:
    project_id = await _create_project(api, api.a_ws_id, api.a_headers)

    first = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=_sample_payload(project_id, code_prefix="Cu", synthesis_date="2026-12-14"),
        headers=api.a_headers,
    )
    other_day = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=_sample_payload(project_id, code_prefix="Cu", synthesis_date="2026-12-15"),
        headers=api.a_headers,
    )
    other_prefix = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=_sample_payload(project_id, code_prefix="Ni", synthesis_date="2026-12-14"),
        headers=api.a_headers,
    )

    assert first.status_code == 201
    assert other_day.status_code == 201
    assert other_prefix.status_code == 201
    assert other_day.json()["code"] == "Cu-261215-B1"
    assert other_prefix.json()["code"] == "Ni-261214-B1"


@pytest.mark.asyncio
async def test_counters_are_per_workspace(api: ApiEnv) -> None:
    proj_a = await _create_project(api, api.a_ws_id, api.a_headers)
    proj_b = await _create_project(api, api.b_ws_id, api.b_headers)

    resp_a = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=_sample_payload(proj_a),
        headers=api.a_headers,
    )
    resp_b = await api.client.post(
        f"/api/v1/w/{api.b_ws_id}/samples",
        json=_sample_payload(proj_b),
        headers=api.b_headers,
    )

    assert resp_a.status_code == 201
    assert resp_b.status_code == 201
    assert resp_a.json()["code"] == "Cu-261214-B1"
    assert resp_b.json()["code"] == "Cu-261214-B1"


@pytest.mark.asyncio
@pytest.mark.parametrize("bad_prefix", ["1Cu", "Cu-1", "ABCDEFGHIJK"])
async def test_bad_prefix_is_422(api: ApiEnv, bad_prefix: str) -> None:
    project_id = await _create_project(api, api.a_ws_id, api.a_headers)

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=_sample_payload(project_id, code_prefix=bad_prefix),
        headers=api.a_headers,
    )

    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_project_of_other_workspace_is_404(api: ApiEnv) -> None:
    proj_b = await _create_project(api, api.b_ws_id, api.b_headers)

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=_sample_payload(proj_b),
        headers=api.a_headers,
    )

    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_archived_project_is_409(api: ApiEnv) -> None:
    project_id = await _create_project(api, api.a_ws_id, api.a_headers)
    patch = await api.client.patch(
        f"/api/v1/w/{api.a_ws_id}/projects/{project_id}",
        json={"status": "archived"},
        headers=api.a_headers,
    )
    assert patch.status_code == 200

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=_sample_payload(project_id),
        headers=api.a_headers,
    )

    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "CONFLICT"


@pytest.mark.asyncio
async def test_bad_conditions_are_422(api: ApiEnv) -> None:
    project_id = await _create_project(api, api.a_ws_id, api.a_headers)

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=_sample_payload(project_id, conditions={"ph": 20}),
        headers=api.a_headers,
    )

    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_extra_condition_keys_are_kept(api: ApiEnv) -> None:
    project_id = await _create_project(api, api.a_ws_id, api.a_headers)

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=_sample_payload(project_id, conditions={"stirring_rpm": 400}),
        headers=api.a_headers,
    )

    assert resp.status_code == 201
    assert resp.json()["conditions"]["stirring_rpm"] == 400


@pytest.mark.asyncio
async def test_get_one(api: ApiEnv) -> None:
    project_id = await _create_project(api, api.a_ws_id, api.a_headers)
    created = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=_sample_payload(project_id, metadata={"tray": "A3"}),
        headers=api.a_headers,
    )
    assert created.status_code == 201
    sample_id = created.json()["id"]

    resp = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/samples/{sample_id}",
        headers=api.a_headers,
    )

    assert resp.status_code == 200
    body = resp.json()
    assert body["id"] == sample_id
    assert body["code"] == "Cu-261214-B1"
    assert body["metadata"] == {"tray": "A3"}


@pytest.mark.asyncio
async def test_get_cross_workspace_is_404(api: ApiEnv) -> None:
    project_id = await _create_project(api, api.a_ws_id, api.a_headers)
    created = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=_sample_payload(project_id),
        headers=api.a_headers,
    )
    assert created.status_code == 201
    sample_id = created.json()["id"]

    resp = await api.client.get(
        f"/api/v1/w/{api.b_ws_id}/samples/{sample_id}",
        headers=api.b_headers,
    )

    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_list_pages_newest_first(api: ApiEnv) -> None:
    project_id = await _create_project(api, api.a_ws_id, api.a_headers)
    codes: list[str] = []
    for idx in range(3):
        resp = await api.client.post(
            f"/api/v1/w/{api.a_ws_id}/samples",
            json=_sample_payload(project_id, material_name=f"Batch {idx + 1}"),
            headers=api.a_headers,
        )
        assert resp.status_code == 201
        codes.append(resp.json()["code"])
        if idx < 2:
            await asyncio.sleep(0.005)

    page1 = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/projects/{project_id}/samples",
        params={"limit": 2},
        headers=api.a_headers,
    )
    assert page1.status_code == 200
    body1 = page1.json()
    assert [item["code"] for item in body1["items"]] == [codes[2], codes[1]]
    assert body1["next_cursor"] is not None

    page2 = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/projects/{project_id}/samples",
        params={"limit": 2, "cursor": body1["next_cursor"]},
        headers=api.a_headers,
    )
    assert page2.status_code == 200
    body2 = page2.json()
    assert [item["code"] for item in body2["items"]] == [codes[0]]
    assert body2["next_cursor"] is None


@pytest.mark.asyncio
async def test_list_filters_by_status(api: ApiEnv) -> None:
    project_id = await _create_project(api, api.a_ws_id, api.a_headers)
    await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=_sample_payload(project_id, status="done"),
        headers=api.a_headers,
    )
    failed = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=_sample_payload(project_id, status="failed"),
        headers=api.a_headers,
    )

    resp = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/projects/{project_id}/samples",
        params={"status": "failed"},
        headers=api.a_headers,
    )

    assert resp.status_code == 200
    items = resp.json()["items"]
    assert [item["id"] for item in items] == [failed.json()["id"]]


@pytest.mark.asyncio
async def test_list_filters_by_prefix(api: ApiEnv) -> None:
    project_id = await _create_project(api, api.a_ws_id, api.a_headers)
    await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=_sample_payload(project_id, code_prefix="Cu"),
        headers=api.a_headers,
    )
    ni = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=_sample_payload(project_id, code_prefix="Ni"),
        headers=api.a_headers,
    )

    resp = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/projects/{project_id}/samples",
        params={"prefix": "Ni"},
        headers=api.a_headers,
    )

    assert resp.status_code == 200
    items = resp.json()["items"]
    assert [item["id"] for item in items] == [ni.json()["id"]]


@pytest.mark.asyncio
async def test_list_filters_by_date_range(api: ApiEnv) -> None:
    project_id = await _create_project(api, api.a_ws_id, api.a_headers)
    await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=_sample_payload(project_id, synthesis_date="2026-12-10"),
        headers=api.a_headers,
    )
    mid = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=_sample_payload(project_id, synthesis_date="2026-12-14"),
        headers=api.a_headers,
    )
    await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=_sample_payload(project_id, synthesis_date="2026-12-20"),
        headers=api.a_headers,
    )

    resp = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/projects/{project_id}/samples",
        params={"date_from": "2026-12-12", "date_to": "2026-12-16"},
        headers=api.a_headers,
    )

    assert resp.status_code == 200
    items = resp.json()["items"]
    assert [item["id"] for item in items] == [mid.json()["id"]]


@pytest.mark.asyncio
async def test_list_unknown_project_is_404(api: ApiEnv) -> None:
    proj_b = await _create_project(api, api.b_ws_id, api.b_headers)

    resp = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/projects/{proj_b}/samples",
        headers=api.a_headers,
    )

    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_viewer_cannot_create(api: ApiEnv) -> None:
    project_id = await _create_project(api, api.a_ws_id, api.a_headers)
    await api.add_member(api.a_ws_id, api.b_user_id, Role.viewer)

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=_sample_payload(project_id),
        headers=api.b_headers,
    )

    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_member_can_create(api: ApiEnv) -> None:
    project_id = await _create_project(api, api.a_ws_id, api.a_headers)
    await api.add_member(api.a_ws_id, api.b_user_id, Role.member)

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=_sample_payload(project_id),
        headers=api.b_headers,
    )

    assert resp.status_code == 201
    assert resp.json()["created_by"] == str(api.b_user_id)
