from __future__ import annotations

from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.context import Role
from app.modules.lab.models import Sample

if TYPE_CHECKING:
    from tests.integration.conftest import ApiEnv


async def _create_project(
    api: ApiEnv,
    ws_id: UUID | None = None,
    headers: dict[str, str] | None = None,
    title: str = "CO2RR Catalysts",
) -> str:
    resp = await api.client.post(
        f"/api/v1/w/{ws_id or api.a_ws_id}/projects",
        json={"title": title},
        headers=headers if headers is not None else api.a_headers,
    )
    assert resp.status_code == 201
    return str(resp.json()["id"])


async def _create_sample(
    api: ApiEnv,
    project_id: str,
    **overrides: Any,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "project_id": project_id,
        "code_prefix": "Cu",
        "material_name": "Cu2O nanocubes",
        "synthesis_date": "2026-12-14",
        "conditions": {"temperature_c": 120.0, "solvent": "water"},
        "notes": "Initial batch",
        "status": "done",
        "metadata": {"tray": "A1"},
    }
    payload.update(overrides)
    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json=payload,
        headers=api.a_headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert isinstance(data, dict)
    return data


@pytest.mark.asyncio
async def test_patch_changes_only_sent_fields(api: ApiEnv) -> None:
    project_id = await _create_project(api)
    sample = await _create_sample(api, project_id, status="planned")

    resp = await api.client.patch(
        f"/api/v1/w/{api.a_ws_id}/samples/{sample['id']}",
        json={"material_name": "CuO nanosheets"},
        headers=api.a_headers,
    )

    assert resp.status_code == 200
    body = resp.json()
    assert body["material_name"] == "CuO nanosheets"
    assert body["notes"] == "Initial batch"
    assert body["status"] == "planned"
    assert body["conditions"] == {"temperature_c": 120.0, "solvent": "water"}


@pytest.mark.asyncio
async def test_patch_replaces_conditions_as_a_whole(api: ApiEnv) -> None:
    project_id = await _create_project(api)
    sample = await _create_sample(api, project_id)

    resp = await api.client.patch(
        f"/api/v1/w/{api.a_ws_id}/samples/{sample['id']}",
        json={"conditions": {"temperature_c": 80.0}},
        headers=api.a_headers,
    )

    assert resp.status_code == 200
    conditions = resp.json()["conditions"]
    assert conditions["temperature_c"] == 80.0
    assert conditions.get("solvent") is None


@pytest.mark.asyncio
async def test_patch_rejects_code_fields(api: ApiEnv) -> None:
    project_id = await _create_project(api)
    sample = await _create_sample(api, project_id)
    sample_url = f"/api/v1/w/{api.a_ws_id}/samples/{sample['id']}"

    forbidden_payloads: list[dict[str, str]] = [
        {"code": "Cu-261214-B9"},
        {"code_prefix": "Ni"},
        {"synthesis_date": "2026-12-20"},
        {"project_id": project_id},
    ]
    for payload in forbidden_payloads:
        resp = await api.client.patch(sample_url, json=payload, headers=api.a_headers)
        assert resp.status_code == 422

    got = await api.client.get(sample_url, headers=api.a_headers)
    assert got.status_code == 200
    assert got.json()["code"] == "Cu-261214-B1"


@pytest.mark.asyncio
async def test_patch_null_material_name_is_422(api: ApiEnv) -> None:
    project_id = await _create_project(api)
    sample = await _create_sample(api, project_id)

    resp = await api.client.patch(
        f"/api/v1/w/{api.a_ws_id}/samples/{sample['id']}",
        json={"material_name": None},
        headers=api.a_headers,
    )

    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_patch_bad_status_is_422(api: ApiEnv) -> None:
    project_id = await _create_project(api)
    sample = await _create_sample(api, project_id)

    resp = await api.client.patch(
        f"/api/v1/w/{api.a_ws_id}/samples/{sample['id']}",
        json={"status": "archived"},
        headers=api.a_headers,
    )

    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_patch_cross_workspace_is_404(api: ApiEnv) -> None:
    project_id = await _create_project(api)
    sample = await _create_sample(api, project_id)

    resp = await api.client.patch(
        f"/api/v1/w/{api.b_ws_id}/samples/{sample['id']}",
        json={"material_name": "Hijacked"},
        headers=api.b_headers,
    )

    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_viewer_cannot_patch(api: ApiEnv) -> None:
    project_id = await _create_project(api)
    sample = await _create_sample(api, project_id)
    await api.add_member(api.a_ws_id, api.b_user_id, Role.viewer)

    resp = await api.client.patch(
        f"/api/v1/w/{api.a_ws_id}/samples/{sample['id']}",
        json={"material_name": "Denied"},
        headers=api.b_headers,
    )

    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_member_cannot_delete(api: ApiEnv) -> None:
    project_id = await _create_project(api)
    sample = await _create_sample(api, project_id)
    await api.add_member(api.a_ws_id, api.b_user_id, Role.member)

    resp = await api.client.delete(
        f"/api/v1/w/{api.a_ws_id}/samples/{sample['id']}",
        headers=api.b_headers,
    )

    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_admin_delete_hides_but_keeps_row(
    api: ApiEnv,
    session: AsyncSession,
) -> None:
    project_id = await _create_project(api)
    sample = await _create_sample(api, project_id)
    sample_id = str(sample["id"])

    deleted = await api.client.delete(
        f"/api/v1/w/{api.a_ws_id}/samples/{sample_id}",
        headers=api.a_headers,
    )
    assert deleted.status_code == 204
    assert deleted.content == b""

    got = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/samples/{sample_id}",
        headers=api.a_headers,
    )
    assert got.status_code == 404

    listed = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/projects/{project_id}/samples",
        headers=api.a_headers,
    )
    assert listed.status_code == 200
    assert listed.json()["items"] == []

    row = await session.get(Sample, UUID(sample_id))
    assert row is not None
    assert row.deleted_at is not None


@pytest.mark.asyncio
async def test_delete_twice_is_404(api: ApiEnv) -> None:
    project_id = await _create_project(api)
    sample = await _create_sample(api, project_id)
    target = f"/api/v1/w/{api.a_ws_id}/samples/{sample['id']}"

    first = await api.client.delete(target, headers=api.a_headers)
    assert first.status_code == 204

    second = await api.client.delete(target, headers=api.a_headers)
    assert second.status_code == 404


@pytest.mark.asyncio
async def test_repeat_creates_child_batch(api: ApiEnv) -> None:
    project_id = await _create_project(api)
    parent = await _create_sample(api, project_id)

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples/{parent['id']}/repeat",
        json={"synthesis_date": "2026-12-14"},
        headers=api.a_headers,
    )

    assert resp.status_code == 201
    body = resp.json()
    assert body["id"] != parent["id"]
    assert body["parent_sample_id"] == parent["id"]
    assert body["code"] == "Cu-261214-B2"
    assert body["conditions"] == parent["conditions"]
    assert body["material_name"] == parent["material_name"]
    assert body["metadata"] == {}


@pytest.mark.asyncio
async def test_repeat_on_other_date_starts_at_b1(api: ApiEnv) -> None:
    project_id = await _create_project(api)
    parent = await _create_sample(api, project_id)

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples/{parent['id']}/repeat",
        json={"synthesis_date": "2026-12-15"},
        headers=api.a_headers,
    )

    assert resp.status_code == 201
    assert resp.json()["code"] == "Cu-261215-B1"


@pytest.mark.asyncio
async def test_repeat_can_override_material_name(api: ApiEnv) -> None:
    project_id = await _create_project(api)
    parent = await _create_sample(api, project_id)

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples/{parent['id']}/repeat",
        json={"synthesis_date": "2026-12-14", "material_name": "Cu2O annealed"},
        headers=api.a_headers,
    )

    assert resp.status_code == 201
    assert resp.json()["material_name"] == "Cu2O annealed"


@pytest.mark.asyncio
async def test_repeat_leaves_parent_unchanged(api: ApiEnv) -> None:
    project_id = await _create_project(api)
    parent = await _create_sample(api, project_id)

    repeat_resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples/{parent['id']}/repeat",
        json={
            "synthesis_date": "2026-12-14",
            "material_name": "Cu2O annealed",
            "notes": "Repeated batch",
            "status": "planned",
        },
        headers=api.a_headers,
    )
    assert repeat_resp.status_code == 201

    got = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/samples/{parent['id']}",
        headers=api.a_headers,
    )
    assert got.status_code == 200
    body = got.json()
    assert body["code"] == "Cu-261214-B1"
    assert body["material_name"] == "Cu2O nanocubes"
    assert body["notes"] == "Initial batch"
    assert body["conditions"] == {"temperature_c": 120.0, "solvent": "water"}
    assert body["metadata"] == {"tray": "A1"}
    assert body["parent_sample_id"] is None


@pytest.mark.asyncio
async def test_repeat_of_deleted_sample_is_404(api: ApiEnv) -> None:
    project_id = await _create_project(api)
    parent = await _create_sample(api, project_id)
    target = f"/api/v1/w/{api.a_ws_id}/samples/{parent['id']}"

    deleted = await api.client.delete(target, headers=api.a_headers)
    assert deleted.status_code == 204

    resp = await api.client.post(
        f"{target}/repeat",
        json={"synthesis_date": "2026-12-14"},
        headers=api.a_headers,
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_repeat_cross_workspace_is_404(api: ApiEnv) -> None:
    project_id = await _create_project(api)
    parent = await _create_sample(api, project_id)

    resp = await api.client.post(
        f"/api/v1/w/{api.b_ws_id}/samples/{parent['id']}/repeat",
        json={"synthesis_date": "2026-12-14"},
        headers=api.b_headers,
    )

    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_repeat_in_archived_project_is_409(api: ApiEnv) -> None:
    project_id = await _create_project(api)
    parent = await _create_sample(api, project_id)

    archived = await api.client.patch(
        f"/api/v1/w/{api.a_ws_id}/projects/{project_id}",
        json={"status": "archived"},
        headers=api.a_headers,
    )
    assert archived.status_code == 200

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples/{parent['id']}/repeat",
        json={"synthesis_date": "2026-12-14"},
        headers=api.a_headers,
    )

    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_viewer_cannot_repeat(api: ApiEnv) -> None:
    project_id = await _create_project(api)
    parent = await _create_sample(api, project_id)
    await api.add_member(api.a_ws_id, api.b_user_id, Role.viewer)

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples/{parent['id']}/repeat",
        json={"synthesis_date": "2026-12-14"},
        headers=api.b_headers,
    )

    assert resp.status_code == 403
