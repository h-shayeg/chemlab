from __future__ import annotations

from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from sqlalchemy import select, update

from app.core.context import Role
from app.core.ids import new_id
from app.modules.lab import models as lab_models

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from tests.integration.conftest import ApiEnv

pytestmark = pytest.mark.asyncio

DEFAULT_METADATA: dict[str, Any] = {
    "two_theta_start": 10,
    "two_theta_end": 80,
    "step": 0.02,
    "radiation": "Cu Kα",
}
INVALID_METADATA: dict[str, Any] = {
    "two_theta_start": "bad",
    "two_theta_end": "bad",
    "step": "bad",
    "radiation": 123,
}
DEFAULT_RUN_AT = "2026-12-15T10:00:00+03:30"
RERUN_AT = "2026-12-16T10:00:00+03:30"
THIRD_RUN_AT = "2026-12-17T10:00:00+03:30"


async def _create_project(
    api: ApiEnv,
    ws_id: UUID,
    headers: dict[str, str],
    title: str = "CO2RR",
) -> dict[str, Any]:
    resp = await api.client.post(
        f"/api/v1/w/{ws_id}/projects",
        json={"title": title},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _create_sample(
    api: ApiEnv,
    ws_id: UUID,
    headers: dict[str, str],
    project_id: str,
) -> dict[str, Any]:
    resp = await api.client.post(
        f"/api/v1/w/{ws_id}/samples",
        json={
            "project_id": project_id,
            "code_prefix": "Cu",
            "material_name": "Cu catalyst",
            "synthesis_date": "2026-12-14",
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _run_payload(sample_id: str, **overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "sample_id": sample_id,
        "test_type_code": "XRD",
        "run_at": DEFAULT_RUN_AT,
        "metadata": dict(DEFAULT_METADATA),
    }
    payload.update(overrides)
    return payload


async def _create_run(
    api: ApiEnv,
    ws_id: UUID,
    headers: dict[str, str],
    sample_id: str,
    **overrides: Any,
) -> dict[str, Any]:
    resp = await api.client.post(
        f"/api/v1/w/{ws_id}/runs",
        json=_run_payload(sample_id, **overrides),
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _setup_run(
    api: ApiEnv,
    **run_overrides: Any,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    project = await _create_project(api, api.a_ws_id, api.a_headers)
    sample = await _create_sample(api, api.a_ws_id, api.a_headers, project["id"])
    run = await _create_run(api, api.a_ws_id, api.a_headers, sample["id"], **run_overrides)
    return project, sample, run


async def _create_rerun(
    api: ApiEnv,
    ws_id: UUID,
    headers: dict[str, str],
    run_id: str,
    run_at: str = RERUN_AT,
    **overrides: Any,
) -> dict[str, Any]:
    payload: dict[str, Any] = {"run_at": run_at}
    payload.update(overrides)
    resp = await api.client.post(
        f"/api/v1/w/{ws_id}/runs/{run_id}/rerun",
        json=payload,
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def test_patch_changes_status(api: ApiEnv) -> None:
    _, _, run = await _setup_run(api)

    resp = await api.client.patch(
        f"/api/v1/w/{api.a_ws_id}/runs/{run['id']}",
        json={"status": "valid"},
        headers=api.a_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "valid"

    fetched = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/runs/{run['id']}",
        headers=api.a_headers,
    )
    assert fetched.status_code == 200
    assert fetched.json()["status"] == "valid"


async def test_patch_changes_only_sent_fields(api: ApiEnv) -> None:
    _, _, run = await _setup_run(
        api,
        instrument="Bruker D8",
        operator="Hadi",
        notes="initial",
    )

    resp = await api.client.patch(
        f"/api/v1/w/{api.a_ws_id}/runs/{run['id']}",
        json={"notes": "updated"},
        headers=api.a_headers,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["notes"] == "updated"
    assert body["instrument"] == "Bruker D8"
    assert body["operator"] == "Hadi"
    assert body["metadata"] == DEFAULT_METADATA
    assert body["run_at"] == run["run_at"]
    assert body["status"] == run["status"]


async def test_patch_replaces_metadata_as_a_whole(
    api: ApiEnv,
    session: AsyncSession,
) -> None:
    test_type = await session.scalar(
        select(lab_models.TestType).where(lab_models.TestType.code == "XRD")
    )
    assert test_type is not None
    schema: dict[str, Any] = test_type.metadata_schema
    required = set(schema.get("required", []))
    optional_keys = [key for key in DEFAULT_METADATA if key not in required]

    if optional_keys:
        _, _, run = await _setup_run(api)
        replacement = {key: val for key, val in DEFAULT_METADATA.items() if key in required}
        if not replacement:
            replacement = {"two_theta_start": 20}
            dropped_key: str | None = "radiation"
        else:
            if "two_theta_start" in replacement:
                replacement["two_theta_start"] = 20
            dropped_key = optional_keys[0]
    elif schema.get("additionalProperties", True) is not False:
        initial = {**DEFAULT_METADATA, "extra_note": "old"}
        _, _, run = await _setup_run(api, metadata=initial)
        replacement = {**DEFAULT_METADATA, "two_theta_start": 20}
        dropped_key = "extra_note"
    else:
        _, _, run = await _setup_run(api)
        replacement = {**DEFAULT_METADATA, "two_theta_start": 20, "two_theta_end": 70}
        dropped_key = None

    resp = await api.client.patch(
        f"/api/v1/w/{api.a_ws_id}/runs/{run['id']}",
        json={"metadata": replacement},
        headers=api.a_headers,
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["metadata"] == replacement
    if dropped_key is not None:
        assert dropped_key not in body["metadata"]


async def test_patch_with_invalid_metadata_is_422_and_keeps_old(api: ApiEnv) -> None:
    _, _, run = await _setup_run(api)

    resp = await api.client.patch(
        f"/api/v1/w/{api.a_ws_id}/runs/{run['id']}",
        json={"metadata": INVALID_METADATA},
        headers=api.a_headers,
    )
    assert resp.status_code == 422

    fetched = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/runs/{run['id']}",
        headers=api.a_headers,
    )
    assert fetched.status_code == 200
    assert fetched.json()["metadata"] == DEFAULT_METADATA


async def test_patch_null_status_is_422(api: ApiEnv) -> None:
    _, _, run = await _setup_run(api)

    resp = await api.client.patch(
        f"/api/v1/w/{api.a_ws_id}/runs/{run['id']}",
        json={"status": None},
        headers=api.a_headers,
    )
    assert resp.status_code == 422


async def test_patch_null_notes_clears_them(api: ApiEnv) -> None:
    _, _, run = await _setup_run(api, notes="keep me?")

    resp = await api.client.patch(
        f"/api/v1/w/{api.a_ws_id}/runs/{run['id']}",
        json={"notes": None},
        headers=api.a_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["notes"] is None


async def test_patch_rejects_sample_id_field(api: ApiEnv) -> None:
    _, _, run = await _setup_run(api)

    resp = await api.client.patch(
        f"/api/v1/w/{api.a_ws_id}/runs/{run['id']}",
        json={"sample_id": str(new_id())},
        headers=api.a_headers,
    )
    assert resp.status_code == 422


async def test_patch_rejects_attempt_no_field(api: ApiEnv) -> None:
    _, _, run = await _setup_run(api)

    resp = await api.client.patch(
        f"/api/v1/w/{api.a_ws_id}/runs/{run['id']}",
        json={"attempt_no": 2},
        headers=api.a_headers,
    )
    assert resp.status_code == 422


async def test_patch_cross_workspace_is_404(api: ApiEnv) -> None:
    _, _, run = await _setup_run(api)

    resp = await api.client.patch(
        f"/api/v1/w/{api.b_ws_id}/runs/{run['id']}",
        json={"status": "valid"},
        headers=api.b_headers,
    )
    assert resp.status_code == 404


async def test_viewer_cannot_patch(api: ApiEnv) -> None:
    _, _, run = await _setup_run(api)
    await api.add_member(api.a_ws_id, api.b_user_id, Role.viewer)

    resp = await api.client.patch(
        f"/api/v1/w/{api.a_ws_id}/runs/{run['id']}",
        json={"status": "valid"},
        headers=api.b_headers,
    )
    assert resp.status_code == 403


async def test_member_cannot_delete(api: ApiEnv) -> None:
    _, _, run = await _setup_run(api)
    await api.add_member(api.a_ws_id, api.b_user_id, Role.member)

    resp = await api.client.delete(
        f"/api/v1/w/{api.a_ws_id}/runs/{run['id']}",
        headers=api.b_headers,
    )
    assert resp.status_code == 403


async def test_admin_delete_hides_run(api: ApiEnv) -> None:
    _, sample, run = await _setup_run(api)

    resp = await api.client.delete(
        f"/api/v1/w/{api.a_ws_id}/runs/{run['id']}",
        headers=api.a_headers,
    )
    assert resp.status_code == 204
    assert resp.content == b""

    get_resp = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/runs/{run['id']}",
        headers=api.a_headers,
    )
    assert get_resp.status_code == 404

    list_resp = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/samples/{sample['id']}/runs",
        headers=api.a_headers,
    )
    assert list_resp.status_code == 200
    assert list_resp.json()["items"] == []


async def test_delete_run_with_live_rerun_is_409(api: ApiEnv) -> None:
    _, _, root = await _setup_run(api)
    await _create_rerun(api, api.a_ws_id, api.a_headers, root["id"])

    resp = await api.client.delete(
        f"/api/v1/w/{api.a_ws_id}/runs/{root['id']}",
        headers=api.a_headers,
    )
    assert resp.status_code == 409


async def test_delete_leaf_then_parent_works(api: ApiEnv) -> None:
    _, _, root = await _setup_run(api)
    child = await _create_rerun(api, api.a_ws_id, api.a_headers, root["id"])

    del_child = await api.client.delete(
        f"/api/v1/w/{api.a_ws_id}/runs/{child['id']}",
        headers=api.a_headers,
    )
    assert del_child.status_code == 204

    del_root = await api.client.delete(
        f"/api/v1/w/{api.a_ws_id}/runs/{root['id']}",
        headers=api.a_headers,
    )
    assert del_root.status_code == 204


async def test_delete_twice_is_404(api: ApiEnv) -> None:
    _, _, run = await _setup_run(api)

    first = await api.client.delete(
        f"/api/v1/w/{api.a_ws_id}/runs/{run['id']}",
        headers=api.a_headers,
    )
    assert first.status_code == 204

    second = await api.client.delete(
        f"/api/v1/w/{api.a_ws_id}/runs/{run['id']}",
        headers=api.a_headers,
    )
    assert second.status_code == 404


async def test_rerun_links_to_parent(api: ApiEnv) -> None:
    _, _, root = await _setup_run(api)

    child = await _create_rerun(api, api.a_ws_id, api.a_headers, root["id"])
    assert child["id"] != root["id"]
    assert child["parent_run_id"] == root["id"]
    assert child["lineage_root_id"] == root["id"]
    assert child["attempt_no"] == 2


async def test_rerun_keeps_sample_and_test_type(api: ApiEnv) -> None:
    _, _, root = await _setup_run(api)

    child = await _create_rerun(api, api.a_ws_id, api.a_headers, root["id"])
    assert child["sample_id"] == root["sample_id"]
    assert child["test_type_code"] == root["test_type_code"]


async def test_rerun_of_rerun_keeps_root(api: ApiEnv) -> None:
    _, _, root = await _setup_run(api)
    child = await _create_rerun(api, api.a_ws_id, api.a_headers, root["id"])
    grandchild = await _create_rerun(
        api,
        api.a_ws_id,
        api.a_headers,
        child["id"],
        run_at=THIRD_RUN_AT,
    )

    assert grandchild["parent_run_id"] == child["id"]
    assert grandchild["lineage_root_id"] == root["id"]
    assert grandchild["attempt_no"] == 3


async def test_two_reruns_of_one_parent_are_siblings(api: ApiEnv) -> None:
    _, _, root = await _setup_run(api)
    first = await _create_rerun(api, api.a_ws_id, api.a_headers, root["id"])
    second = await _create_rerun(
        api,
        api.a_ws_id,
        api.a_headers,
        root["id"],
        run_at=THIRD_RUN_AT,
    )

    assert first["id"] != second["id"]
    assert first["parent_run_id"] == root["id"]
    assert second["parent_run_id"] == root["id"]
    assert first["lineage_root_id"] == root["id"]
    assert second["lineage_root_id"] == root["id"]
    assert first["attempt_no"] == 2
    assert second["attempt_no"] == 2


async def test_rerun_copies_metadata_when_not_sent(api: ApiEnv) -> None:
    _, _, root = await _setup_run(api)

    child = await _create_rerun(api, api.a_ws_id, api.a_headers, root["id"])
    assert child["metadata"] == DEFAULT_METADATA


async def test_rerun_uses_sent_metadata(api: ApiEnv) -> None:
    _, _, root = await _setup_run(api)
    custom_meta = {**DEFAULT_METADATA, "two_theta_start": 20, "two_theta_end": 70, "step": 0.05}

    child = await _create_rerun(
        api,
        api.a_ws_id,
        api.a_headers,
        root["id"],
        metadata=custom_meta,
    )
    assert child["metadata"] == custom_meta


async def test_rerun_copies_instrument_and_operator_when_not_sent(api: ApiEnv) -> None:
    _, _, root = await _setup_run(
        api,
        instrument="Bruker D8",
        operator="Hadi",
        notes="root only",
    )

    child = await _create_rerun(api, api.a_ws_id, api.a_headers, root["id"])
    assert child["instrument"] == "Bruker D8"
    assert child["operator"] == "Hadi"
    assert child["notes"] is None


async def test_rerun_with_null_instrument_and_operator_leaves_them_empty(api: ApiEnv) -> None:
    _, _, root = await _setup_run(api, instrument="Bruker D8", operator="Hadi")

    child = await _create_rerun(
        api, api.a_ws_id, api.a_headers, root["id"], instrument=None, operator=None
    )
    assert child["instrument"] is None
    assert child["operator"] is None


async def test_rerun_clears_one_field_and_copies_the_other(api: ApiEnv) -> None:
    _, _, root = await _setup_run(api, instrument="Bruker D8", operator="Hadi")

    child = await _create_rerun(api, api.a_ws_id, api.a_headers, root["id"], operator=None)
    assert child["instrument"] == "Bruker D8"
    assert child["operator"] is None


async def test_rerun_with_invalid_metadata_is_422(api: ApiEnv) -> None:
    _, _, root = await _setup_run(api)

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/runs/{root['id']}/rerun",
        json={"run_at": RERUN_AT, "metadata": INVALID_METADATA},
        headers=api.a_headers,
    )
    assert resp.status_code == 422


async def test_rerun_rejects_sample_id_field(api: ApiEnv) -> None:
    _, _, root = await _setup_run(api)

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/runs/{root['id']}/rerun",
        json={"run_at": RERUN_AT, "sample_id": root["sample_id"]},
        headers=api.a_headers,
    )
    assert resp.status_code == 422


async def test_rerun_rejects_test_type_code_field(api: ApiEnv) -> None:
    _, _, root = await _setup_run(api)

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/runs/{root['id']}/rerun",
        json={"run_at": RERUN_AT, "test_type_code": "XRD"},
        headers=api.a_headers,
    )
    assert resp.status_code == 422


async def test_rerun_leaves_parent_unchanged(api: ApiEnv) -> None:
    _, _, root = await _setup_run(
        api,
        status="failed",
        instrument="Bruker D8",
        operator="Hadi",
        notes="first try",
    )
    await _create_rerun(
        api,
        api.a_ws_id,
        api.a_headers,
        root["id"],
        status="valid",
        instrument="Rigaku",
        operator="Ali",
        notes="second try",
        metadata={**DEFAULT_METADATA, "two_theta_start": 20},
    )

    fetched = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/runs/{root['id']}",
        headers=api.a_headers,
    )
    assert fetched.status_code == 200
    assert fetched.json() == root


async def test_rerun_of_deleted_run_is_404(api: ApiEnv) -> None:
    _, _, root = await _setup_run(api)
    del_resp = await api.client.delete(
        f"/api/v1/w/{api.a_ws_id}/runs/{root['id']}",
        headers=api.a_headers,
    )
    assert del_resp.status_code == 204

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/runs/{root['id']}/rerun",
        json={"run_at": RERUN_AT},
        headers=api.a_headers,
    )
    assert resp.status_code == 404


async def test_rerun_cross_workspace_is_404(api: ApiEnv) -> None:
    _, _, root = await _setup_run(api)

    resp = await api.client.post(
        f"/api/v1/w/{api.b_ws_id}/runs/{root['id']}/rerun",
        json={"run_at": RERUN_AT},
        headers=api.b_headers,
    )
    assert resp.status_code == 404


async def test_rerun_in_archived_project_is_409(
    api: ApiEnv,
    session: AsyncSession,
) -> None:
    project, _, root = await _setup_run(api)
    await session.execute(
        update(lab_models.Project)
        .where(lab_models.Project.id == UUID(project["id"]))
        .values(status="archived")
    )
    session.expire_all()

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/runs/{root['id']}/rerun",
        json={"run_at": RERUN_AT},
        headers=api.a_headers,
    )
    assert resp.status_code == 409


async def test_rerun_works_after_test_type_is_deactivated(
    api: ApiEnv,
    session: AsyncSession,
) -> None:
    _, _, root = await _setup_run(api)
    await session.execute(
        update(lab_models.TestType).where(lab_models.TestType.code == "XRD").values(is_active=False)
    )
    session.expire_all()

    child = await _create_rerun(api, api.a_ws_id, api.a_headers, root["id"])
    assert child["test_type_code"] == "XRD"
    assert child["attempt_no"] == 2


async def test_viewer_cannot_rerun(api: ApiEnv) -> None:
    _, _, root = await _setup_run(api)
    await api.add_member(api.a_ws_id, api.b_user_id, Role.viewer)

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/runs/{root['id']}/rerun",
        json={"run_at": RERUN_AT},
        headers=api.b_headers,
    )
    assert resp.status_code == 403


async def test_lineage_lists_chain_in_attempt_order(api: ApiEnv) -> None:
    _, _, root = await _setup_run(api)
    child = await _create_rerun(api, api.a_ws_id, api.a_headers, root["id"])
    grandchild = await _create_rerun(
        api,
        api.a_ws_id,
        api.a_headers,
        child["id"],
        run_at=THIRD_RUN_AT,
    )

    resp = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/runs/{grandchild['id']}/lineage",
        headers=api.a_headers,
    )
    assert resp.status_code == 200, resp.text
    ids = [item["id"] for item in resp.json()]
    assert ids == [root["id"], child["id"], grandchild["id"]]


async def test_lineage_is_same_from_any_member(api: ApiEnv) -> None:
    _, _, root = await _setup_run(api)
    child = await _create_rerun(api, api.a_ws_id, api.a_headers, root["id"])
    grandchild = await _create_rerun(
        api,
        api.a_ws_id,
        api.a_headers,
        child["id"],
        run_at=THIRD_RUN_AT,
    )

    from_root = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/runs/{root['id']}/lineage",
        headers=api.a_headers,
    )
    from_leaf = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/runs/{grandchild['id']}/lineage",
        headers=api.a_headers,
    )
    assert from_root.status_code == 200
    assert from_leaf.status_code == 200
    assert [item["id"] for item in from_root.json()] == [item["id"] for item in from_leaf.json()]


async def test_lineage_hides_deleted_runs(api: ApiEnv) -> None:
    _, _, root = await _setup_run(api)
    child = await _create_rerun(api, api.a_ws_id, api.a_headers, root["id"])
    grandchild = await _create_rerun(
        api,
        api.a_ws_id,
        api.a_headers,
        child["id"],
        run_at=THIRD_RUN_AT,
    )
    del_resp = await api.client.delete(
        f"/api/v1/w/{api.a_ws_id}/runs/{grandchild['id']}",
        headers=api.a_headers,
    )
    assert del_resp.status_code == 204

    resp = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/runs/{root['id']}/lineage",
        headers=api.a_headers,
    )
    assert resp.status_code == 200
    assert [item["id"] for item in resp.json()] == [root["id"], child["id"]]


async def test_lineage_does_not_mix_other_chains(api: ApiEnv) -> None:
    _, sample, root1 = await _setup_run(api)
    child1 = await _create_rerun(api, api.a_ws_id, api.a_headers, root1["id"])
    root2 = await _create_run(api, api.a_ws_id, api.a_headers, sample["id"])
    child2 = await _create_rerun(api, api.a_ws_id, api.a_headers, root2["id"])

    resp1 = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/runs/{root1['id']}/lineage",
        headers=api.a_headers,
    )
    resp2 = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/runs/{root2['id']}/lineage",
        headers=api.a_headers,
    )
    assert resp1.status_code == 200
    assert resp2.status_code == 200
    assert [item["id"] for item in resp1.json()] == [root1["id"], child1["id"]]
    assert [item["id"] for item in resp2.json()] == [root2["id"], child2["id"]]


async def test_lineage_of_missing_run_is_404(api: ApiEnv) -> None:
    resp = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/runs/{new_id()}/lineage",
        headers=api.a_headers,
    )
    assert resp.status_code == 404


async def test_viewer_can_read_lineage(api: ApiEnv) -> None:
    _, _, root = await _setup_run(api)
    child = await _create_rerun(api, api.a_ws_id, api.a_headers, root["id"])
    await api.add_member(api.a_ws_id, api.b_user_id, Role.viewer)

    resp = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/runs/{root['id']}/lineage",
        headers=api.b_headers,
    )
    assert resp.status_code == 200
    assert [item["id"] for item in resp.json()] == [root["id"], child["id"]]
