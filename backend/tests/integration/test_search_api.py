from __future__ import annotations

import json
from datetime import date
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from sqlalchemy import text
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.expression import ClauseElement, Executable

from app.core.context import Role
from app.modules.lab import sample_repository

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from tests.integration.conftest import ApiEnv

XRD = {"two_theta_start": 10, "two_theta_end": 80, "step": 0.02, "radiation": "Cu Kα"}


async def _post(api: ApiEnv, path: str, body: dict[str, Any], ws: UUID, headers: dict[str, str]):
    resp = await api.client.post(f"/api/v1/w/{ws}{path}", json=body, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _sample(
    api: ApiEnv,
    project_id: str,
    material: str,
    day: str = "2026-12-14",
    conditions: dict[str, Any] | None = None,
    prefix: str = "Cu",
) -> dict[str, Any]:
    body = {
        "project_id": project_id,
        "code_prefix": prefix,
        "material_name": material,
        "synthesis_date": day,
        "conditions": conditions or {},
    }
    return await _post(api, "/samples", body, api.a_ws_id, api.a_headers)


async def _search(api: ApiEnv, **params: Any) -> list[str]:
    for key in ("conditions", "run_metadata"):
        if key in params and isinstance(params[key], dict):
            params[key] = json.dumps(params[key])
    resp = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/search", params=params, headers=api.a_headers
    )
    assert resp.status_code == 200, resp.text
    return [item["material_name"] for item in resp.json()["items"]]


async def _project(api: ApiEnv, title: str = "CO2RR") -> str:
    created = await _post(api, "/projects", {"title": title}, api.a_ws_id, api.a_headers)
    return created["id"]


async def test_search_filters(api: ApiEnv) -> None:
    project = await _project(api)
    water = await _sample(
        api,
        project,
        "Copper oxide",
        "2026-11-01",
        {"solvent": "water", "temperature_c": 180, "reagents": [{"name": "urea", "amount": 2}]},
    )
    await _sample(api, project, "اكسيد روي", "2026-12-14", {"solvent": "ethanol"}, "Zn")
    await _post(
        api,
        "/runs",
        {
            "sample_id": water["id"],
            "test_type_code": "XRD",
            "run_at": "2026-12-15T10:00:00+03:30",
            "metadata": XRD,
        },
        api.a_ws_id,
        api.a_headers,
    )

    assert await _search(api) == ["اكسيد روي", "Copper oxide"]
    assert await _search(api, q="copper") == ["Copper oxide"]
    assert await _search(api, q=water["code"].lower()) == ["Copper oxide"]
    # Persian keyboard finds a name typed with Arabic letters.
    assert await _search(api, q="اکسید روی") == ["اكسيد روي"]
    assert await _search(api, q="%") == []
    assert await _search(api, date_from="2026-12-01") == ["اكسيد روي"]
    assert await _search(api, date_to="2026-12-01") == ["Copper oxide"]
    assert await _search(api, conditions={"solvent": "water", "temperature_c": 180.0}) == [
        "Copper oxide"
    ]
    assert await _search(api, conditions={"reagents": [{"name": "urea"}]}) == ["Copper oxide"]
    assert await _search(api, conditions={"solvent": "acetone"}) == []
    assert await _search(api, test_type="XRD") == ["Copper oxide"]
    assert await _search(api, test_type="SEM") == []
    assert await _search(api, test_type="XRD", run_metadata={"radiation": "Cu Kα"}) == [
        "Copper oxide"
    ]
    assert await _search(api, test_type="XRD", run_metadata={"step": 0.05}) == []


async def test_search_hides_deleted_and_other_workspaces(api: ApiEnv) -> None:
    project = await _project(api)
    gone = await _sample(api, project, "Gone")
    await _sample(api, project, "Kept")
    resp = await api.client.delete(
        f"/api/v1/w/{api.a_ws_id}/samples/{gone['id']}", headers=api.a_headers
    )
    assert resp.status_code == 204, resp.text

    assert await _search(api) == ["Kept"]
    theirs = await api.client.get(f"/api/v1/w/{api.b_ws_id}/search", headers=api.b_headers)
    assert theirs.json()["items"] == []
    foreign = await api.client.get(f"/api/v1/w/{api.a_ws_id}/search", headers=api.b_headers)
    assert foreign.status_code == 404

    await api.add_member(api.a_ws_id, api.b_user_id, Role.viewer)
    member = await api.client.get(f"/api/v1/w/{api.a_ws_id}/search", headers=api.b_headers)
    assert [item["project_title"] for item in member.json()["items"]] == ["CO2RR"]


async def test_search_pagination(api: ApiEnv) -> None:
    project = await _project(api)
    for name in ("one", "two", "three"):
        await _sample(api, project, name)
    url = f"/api/v1/w/{api.a_ws_id}/search"
    first = (await api.client.get(url, params={"limit": 2}, headers=api.a_headers)).json()
    rest = await api.client.get(
        url, params={"limit": 2, "cursor": first["next_cursor"]}, headers=api.a_headers
    )
    names = [item["material_name"] for item in first["items"] + rest.json()["items"]]
    assert sorted(names) == ["one", "three", "two"]
    assert rest.json()["next_cursor"] is None


@pytest.mark.parametrize(
    "raw",
    ["nope", "[1]", '"x"', '{"a": NaN}', '{"a": 1e999}', '{"a": "\\u0000"}', '{"a": "\\ud800"}'],
)
async def test_search_rejects_bad_filters(api: ApiEnv, raw: str) -> None:
    resp = await api.client.get(
        f"/api/v1/w/{api.a_ws_id}/search", params={"conditions": raw}, headers=api.a_headers
    )
    assert resp.status_code == 422, resp.text


class _Explain(Executable, ClauseElement):
    inherit_cache = False

    def __init__(self, statement: ClauseElement) -> None:
        self.statement = statement


@compiles(_Explain)
def _compile_explain(element: _Explain, compiler: Any, **kw: Any) -> str:
    return "EXPLAIN " + compiler.process(element.statement, **kw)


async def _plan(session: AsyncSession, ws_id: UUID, **filters: Any) -> str:
    params: dict[str, Any] = {
        "text": None,
        "test_type_code": None,
        "date_from": None,
        "date_to": None,
        "conditions": None,
        "run_metadata": None,
        "limit": 20,
        "after": None,
    }
    stmt = sample_repository.search_stmt(ws_id, **(params | filters))
    rows = await session.execute(_Explain(stmt))
    return "\n".join(str(row[0]) for row in rows.cursor.fetchall())


async def test_jsonb_filters_use_the_gin_indexes(api: ApiEnv, session: AsyncSession) -> None:
    project = await _project(api)
    first = await _sample(api, project, "seed", date(2026, 12, 14).isoformat())
    # Enough rows, with the searched values rare, for the planner to have a real choice.
    await session.execute(
        text(
            """
            INSERT INTO samples (id, workspace_id, project_id, code, code_prefix, batch_no,
                material_name, synthesis_date, conditions, qr_token, created_by)
            SELECT gen_random_uuid(), workspace_id, project_id, 'B-' || n, 'B', n, 'bulk',
                synthesis_date, jsonb_build_object('solvent', 'solvent-' || (n % 1000)),
                'bulk-' || n, created_by
            FROM samples, generate_series(1, 5000) AS n WHERE id = :id
            """
        ),
        {"id": first["id"]},
    )
    await session.execute(
        text(
            """
            WITH rows AS (
                SELECT gen_random_uuid() AS id, s.workspace_id, s.id AS sample_id, s.created_by,
                    s.batch_no
                FROM samples s WHERE s.code_prefix = 'B'
            )
            INSERT INTO test_runs (id, workspace_id, sample_id, test_type_code, run_at,
                lineage_root_id, metadata, created_by)
            SELECT id, workspace_id, sample_id, 'XRD', now(), id,
                jsonb_build_object('radiation', 'r-' || (batch_no % 1000)), created_by
            FROM rows
            """
        )
    )
    await session.execute(text("ANALYZE samples, test_runs, projects"))

    plan = await _plan(session, api.a_ws_id, conditions={"solvent": "solvent-7"})
    assert "ix_samples_conditions" in plan, plan
    plan = await _plan(session, api.a_ws_id, run_metadata={"radiation": "r-7"})
    assert "ix_test_runs_metadata" in plan, plan
