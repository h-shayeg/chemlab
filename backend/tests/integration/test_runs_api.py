from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.core.context import Role
from app.core.ids import new_id
from app.modules.lab import models as lab_models

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from tests.integration.conftest import ApiEnv

DEFAULT_METADATA: dict[str, Any] = {
    "two_theta_start": 10,
    "two_theta_end": 80,
    "step": 0.02,
    "radiation": "Cu Kα",
}
DEFAULT_RUN_AT = "2026-12-15T10:00:00+03:30"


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


async def test_create_run_is_root_of_its_lineage(api: ApiEnv) -> None:
    project = await _create_project(api, api.a_ws_id, api.a_headers)
    sample = await _create_sample(api, api.a_ws_id, api.a_headers, project["id"])
    run = await _create_run(api, api.a_ws_id, api.a_headers, sample["id"])

    assert run["attempt_no"] == 1
    assert run["lineage_root_id"] == run["id"]
    assert run["parent_run_id"] is None


async def test_create_default_status_is_pending(api: ApiEnv) -> None:
    project = await _create_project(api, api.a_ws_id, api.a_headers)
    sample = await _create_sample(api, api.a_ws_id, api.a_headers, project["id"])
    run = await _create_run(api, api.a_ws_id, api.a_headers, sample["id"])

    assert run["status"] == "pending"


async def test_create_stores_schema_version_of_test_type(api: ApiEnv) -> None:
    project = await _create_project(api, api.a_ws_id, api.a_headers)
    sample = await _create_sample(api, api.a_ws_id, api.a_headers, project["id"])
    run = await _create_run(api, api.a_ws_id, api.a_headers, sample["id"])

    assert run["schema_version"] == 1


async def test_create_keeps_extra_metadata_keys(api: ApiEnv) -> None:
    project = await _create_project(api, api.a_ws_id, api.a_headers)
    sample = await _create_sample(api, api.a_ws_id, api.a_headers, project["id"])
    meta = {**DEFAULT_METADATA, "slit_mm": 0.6}
    run = await _create_run(api, api.a_ws_id, api.a_headers, sample["id"], metadata=meta)

    assert run["metadata"]["slit_mm"] == 0.6


async def test_create_with_wrong_metadata_type_is_422(api: ApiEnv) -> None:
    project = await _create_project(api, api.a_ws_id, api.a_headers)
    sample = await _create_sample(api, api.a_ws_id, api.a_headers, project["id"])
    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/runs",
        json=_run_payload(sample["id"], metadata={**DEFAULT_METADATA, "step": "fast"}),
        headers=api.a_headers,
    )

    assert resp.status_code == 422
    err = resp.json()["error"]
    assert err["code"] == "VALIDATION_ERROR"
    assert any(d["loc"] == ["body", "metadata", "step"] for d in err["details"])


async def test_create_with_bad_enum_is_422(api: ApiEnv) -> None:
    project = await _create_project(api, api.a_ws_id, api.a_headers)
    sample = await _create_sample(api, api.a_ws_id, api.a_headers, project["id"])
    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/runs",
        json=_run_payload(sample["id"], metadata={**DEFAULT_METADATA, "radiation": "Fe Kα"}),
        headers=api.a_headers,
    )

    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"


async def test_create_with_unknown_test_type_is_422(api: ApiEnv) -> None:
    project = await _create_project(api, api.a_ws_id, api.a_headers)
    sample = await _create_sample(api, api.a_ws_id, api.a_headers, project["id"])
    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/runs",
        json=_run_payload(sample["id"], test_type_code="UNKNOWN"),
        headers=api.a_headers,
    )

    assert resp.status_code == 422
    err = resp.json()["error"]
    assert err["code"] == "VALIDATION_ERROR"
    assert any(d["loc"] == ["body", "test_type_code"] for d in err["details"])


async def test_create_with_inactive_test_type_is_422(
    api: ApiEnv,
    session: AsyncSession,
) -> None:
    project = await _create_project(api, api.a_ws_id, api.a_headers)
    sample = await _create_sample(api, api.a_ws_id, api.a_headers, project["id"])
    xrd = await session.scalar(select(lab_models.TestType).where(lab_models.TestType.code == "XRD"))
    assert xrd is not None
    if hasattr(xrd, "is_active"):
        xrd.is_active = False
    else:
        xrd.active = False
    await session.flush()

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/runs",
        json=_run_payload(sample["id"]),
        headers=api.a_headers,
    )

    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"


async def test_create_with_naive_run_at_is_422(api: ApiEnv) -> None:
    project = await _create_project(api, api.a_ws_id, api.a_headers)
    sample = await _create_sample(api, api.a_ws_id, api.a_headers, project["id"])
    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/runs",
        json=_run_payload(sample["id"], run_at="2026-12-15T10:00:00"),
        headers=api.a_headers,
    )

    assert resp.status_code == 422


async def test_create_rejects_parent_run_id_field(api: ApiEnv) -> None:
    project = await _create_project(api, api.a_ws_id, api.a_headers)
    sample = await _create_sample(api, api.a_ws_id, api.a_headers, project["id"])
    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/runs",
        json=_run_payload(sample["id"], parent_run_id=str(new_id())),
        headers=api.a_headers,
    )

    assert resp.status_code == 422


async def test_create_for_deleted_sample_is_404(
    api: ApiEnv,
    session: AsyncSession,
) -> None:
    project = await _create_project(api, api.a_ws_id, api.a_headers)
    sample = await _create_sample(api, api.a_ws_id, api.a_headers, project["id"])
    await session.execute(
        update(lab_models.Sample)
        .where(lab_models.Sample.id == UUID(sample["id"]))
        .values(deleted_at=datetime.now(UTC))
    )
    await session.flush()

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/runs",
        json=_run_payload(sample["id"]),
        headers=api.a_headers,
    )

    assert resp.status_code == 404


async def test_create_with_other_workspace_sample_is_404(api: ApiEnv) -> None:
    b_project = await _create_project(api, api.b_ws_id, api.b_headers)
    b_sample = await _create_sample(api, api.b_ws_id, api.b_headers, b_project["id"])

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/runs",
        json=_run_payload(b_sample["id"]),
        headers=api.a_headers,
    )

    assert resp.status_code == 404


async def test_create_in_archived_project_is_409(
    api: ApiEnv,
    session: AsyncSession,
) -> None:
    project = await _create_project(api, api.a_ws_id, api.a_headers)
    sample = await _create_sample(api, api.a_ws_id, api.a_headers, project["id"])
    await session.execute(
        update(lab_models.Project)
        .where(lab_models.Project.id == UUID(project["id"]))
        .values(status="archived")
    )
    await session.flush()

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/runs",
        json=_run_payload(sample["id"]),
        headers=api.a_headers,
    )

    assert resp.status_code == 409


async def test_viewer_cannot_create(api: ApiEnv) -> None:
    project = await _create_project(api, api.a_ws_id, api.a_headers)
    sample = await _create_sample(api, api.a_ws_id, api.a_headers, project["id"])
    await api.add_member(api.a_ws_id, api.b_user_id, Role.viewer)

    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/runs",
        json=_run_payload(sample["id"]),
        headers=api.b_headers,
    )

    assert resp.status_code == 403


async def test_get_run_returns_it(api: ApiEnv) -> None:
    project = await _create_project(api, api.a_ws_id, api.a_headers)
    sample = await _create_sample(api, api.a_ws_id, api.a_headers, project["id"])
    run = await _create_run(api, api.a_ws_id, api.a_headers, sample["id"])

    resp = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/runs/{run['id']}",
        headers=api.a_headers,
    )

    assert resp.status_code == 200
    body = resp.json()
    assert body["id"] == run["id"]
    assert body["metadata"] == DEFAULT_METADATA


async def test_get_cross_workspace_is_404(api: ApiEnv) -> None:
    project = await _create_project(api, api.a_ws_id, api.a_headers)
    sample = await _create_sample(api, api.a_ws_id, api.a_headers, project["id"])
    run = await _create_run(api, api.a_ws_id, api.a_headers, sample["id"])

    resp = await api.client.get(
        f"/api/v1/w/{api.b_ws_id}/runs/{run['id']}",
        headers=api.b_headers,
    )

    assert resp.status_code == 404


async def test_list_sample_runs_newest_run_at_first(api: ApiEnv) -> None:
    project = await _create_project(api, api.a_ws_id, api.a_headers)
    sample = await _create_sample(api, api.a_ws_id, api.a_headers, project["id"])
    r1 = await _create_run(
        api,
        api.a_ws_id,
        api.a_headers,
        sample["id"],
        run_at="2026-12-15T10:00:00+00:00",
    )
    r3 = await _create_run(
        api,
        api.a_ws_id,
        api.a_headers,
        sample["id"],
        run_at="2026-12-15T12:00:00+00:00",
    )
    r2 = await _create_run(
        api,
        api.a_ws_id,
        api.a_headers,
        sample["id"],
        run_at="2026-12-15T11:00:00+00:00",
    )

    resp = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/samples/{sample['id']}/runs",
        headers=api.a_headers,
    )

    assert resp.status_code == 200
    ids = [item["id"] for item in resp.json()["items"]]
    assert ids == [r3["id"], r2["id"], r1["id"]]


async def test_list_filters_by_test_type(
    api: ApiEnv,
    session: AsyncSession,
) -> None:
    project = await _create_project(api, api.a_ws_id, api.a_headers)
    sample = await _create_sample(api, api.a_ws_id, api.a_headers, project["id"])
    other_type = await session.scalar(
        select(lab_models.TestType)
        .where(lab_models.TestType.code != "XRD")
        .order_by(lab_models.TestType.code)
        .limit(1)
    )
    assert other_type is not None
    xrd_run = await _create_run(api, api.a_ws_id, api.a_headers, sample["id"])
    await _create_run(
        api,
        api.a_ws_id,
        api.a_headers,
        sample["id"],
        test_type_code=other_type.code,
        metadata={},
    )

    resp = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/samples/{sample['id']}/runs",
        params={"test_type": "XRD"},
        headers=api.a_headers,
    )

    assert resp.status_code == 200
    items = resp.json()["items"]
    assert [item["id"] for item in items] == [xrd_run["id"]]


async def test_list_filters_by_status(api: ApiEnv) -> None:
    project = await _create_project(api, api.a_ws_id, api.a_headers)
    sample = await _create_sample(api, api.a_ws_id, api.a_headers, project["id"])
    await _create_run(api, api.a_ws_id, api.a_headers, sample["id"], status="pending")
    valid_run = await _create_run(api, api.a_ws_id, api.a_headers, sample["id"], status="valid")

    resp = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/samples/{sample['id']}/runs",
        params={"status": "valid"},
        headers=api.a_headers,
    )

    assert resp.status_code == 200
    items = resp.json()["items"]
    assert [item["id"] for item in items] == [valid_run["id"]]


async def test_list_pages_with_cursor(api: ApiEnv) -> None:
    project = await _create_project(api, api.a_ws_id, api.a_headers)
    sample = await _create_sample(api, api.a_ws_id, api.a_headers, project["id"])
    created = [
        await _create_run(
            api,
            api.a_ws_id,
            api.a_headers,
            sample["id"],
            run_at=f"2026-12-15T1{i}:00:00+00:00",
        )
        for i in range(3)
    ]

    page1 = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/samples/{sample['id']}/runs",
        params={"limit": 2},
        headers=api.a_headers,
    )
    assert page1.status_code == 200
    body1 = page1.json()
    assert len(body1["items"]) == 2
    assert body1["next_cursor"] is not None

    page2 = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/samples/{sample['id']}/runs",
        params={"limit": 2, "cursor": body1["next_cursor"]},
        headers=api.a_headers,
    )
    assert page2.status_code == 200
    body2 = page2.json()
    assert len(body2["items"]) == 1
    assert body2["next_cursor"] is None

    seen_ids = [item["id"] for item in body1["items"] + body2["items"]]
    assert len(set(seen_ids)) == 3
    assert seen_ids == [created[2]["id"], created[1]["id"], created[0]["id"]]


async def test_list_for_missing_sample_is_404(api: ApiEnv) -> None:
    resp = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/samples/{new_id()}/runs",
        headers=api.a_headers,
    )

    assert resp.status_code == 404


async def test_db_rejects_child_with_attempt_one(
    api: ApiEnv,
    session: AsyncSession,
) -> None:
    project = await _create_project(api, api.a_ws_id, api.a_headers)
    sample = await _create_sample(api, api.a_ws_id, api.a_headers, project["id"])
    parent = await _create_run(api, api.a_ws_id, api.a_headers, sample["id"])

    bad_child = lab_models.TestRun(
        id=new_id(),
        workspace_id=api.a_ws_id,
        sample_id=UUID(sample["id"]),
        test_type_code="XRD",
        run_at=datetime(2026, 12, 15, 11, 0, tzinfo=UTC),
        status="pending",
        parent_run_id=UUID(parent["id"]),
        lineage_root_id=UUID(parent["id"]),
        attempt_no=1,
        meta={},
        schema_version=1,
        created_by=api.a_user_id,
    )
    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            session.add(bad_child)
            await session.flush()
