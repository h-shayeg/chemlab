from __future__ import annotations

from typing import TYPE_CHECKING

import jsonschema
import pytest
from jsonschema import Draft202012Validator
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError

from app.modules.lab import models as lab_models

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from tests.integration.conftest import ApiEnv


async def test_list_requires_token(api: ApiEnv) -> None:
    resp = await api.client.get("/api/v1/test-types")
    assert resp.status_code == 401


async def test_list_returns_21_types(api: ApiEnv) -> None:
    resp = await api.client.get("/api/v1/test-types", headers=api.a_headers)
    assert resp.status_code == 200
    assert len(resp.json()) == 21


async def test_list_is_ordered_by_sort_order(api: ApiEnv) -> None:
    resp = await api.client.get("/api/v1/test-types", headers=api.a_headers)
    assert resp.status_code == 200
    items = resp.json()
    assert items[0]["code"] == "FTIR"
    assert items[-1]["code"] == "LSV"
    orders = [item["sort_order"] for item in items]
    assert orders == sorted(orders)


async def test_codes_are_unique(api: ApiEnv) -> None:
    resp = await api.client.get("/api/v1/test-types", headers=api.a_headers)
    assert resp.status_code == 200
    codes = [item["code"] for item in resp.json()]
    assert len(codes) == len(set(codes))


async def test_categories_are_the_five_known_ones(api: ApiEnv) -> None:
    resp = await api.client.get("/api/v1/test-types", headers=api.a_headers)
    assert resp.status_code == 200
    categories = {item["category"] for item in resp.json()}
    assert categories == {
        "spectroscopy",
        "microscopy",
        "structural",
        "thermal",
        "electrochemistry",
    }


async def test_every_schema_is_valid_json_schema(api: ApiEnv) -> None:
    resp = await api.client.get("/api/v1/test-types", headers=api.a_headers)
    assert resp.status_code == 200
    for item in resp.json():
        jsonschema.Draft202012Validator.check_schema(item["metadata_schema"])


async def test_every_type_has_both_names(api: ApiEnv) -> None:
    resp = await api.client.get("/api/v1/test-types", headers=api.a_headers)
    assert resp.status_code == 200
    for item in resp.json():
        assert isinstance(item["name_en"], str) and item["name_en"].strip()
        assert isinstance(item["name_fa"], str) and item["name_fa"].strip()


async def test_xrd_schema_has_radiation_enum_and_chart_axes(api: ApiEnv) -> None:
    resp = await api.client.get("/api/v1/test-types", headers=api.a_headers)
    assert resp.status_code == 200
    by_code = {item["code"]: item for item in resp.json()}
    schema = by_code["XRD"]["metadata_schema"]
    assert "Cu Kα" in schema["properties"]["radiation"]["enum"]
    assert schema["x-chart"]["x"] == "2θ (°)"


async def test_microscopy_types_have_no_chart(api: ApiEnv) -> None:
    resp = await api.client.get("/api/v1/test-types", headers=api.a_headers)
    assert resp.status_code == 200
    by_code = {item["code"]: item for item in resp.json()}
    for code in ("SEM", "TEM", "AFM"):
        assert "x-chart" not in by_code[code]["metadata_schema"]


async def test_inactive_type_is_hidden(api: ApiEnv, session: AsyncSession) -> None:
    await session.execute(
        update(lab_models.TestType).where(lab_models.TestType.code == "XRD").values(is_active=False)
    )
    await session.flush()

    resp = await api.client.get("/api/v1/test-types", headers=api.a_headers)
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) == 20
    assert all(item["code"] != "XRD" for item in items)


async def test_response_has_cache_header(api: ApiEnv) -> None:
    resp = await api.client.get("/api/v1/test-types", headers=api.a_headers)
    assert resp.status_code == 200
    assert resp.headers.get("cache-control") == "private, max-age=3600"


async def test_db_rejects_unknown_category(session: AsyncSession) -> None:
    with pytest.raises(IntegrityError):
        async with session.begin_nested():
            session.add(
                lab_models.TestType(
                    code="MAGIC",
                    category="magic",
                    name_en="Magic",
                    name_fa="جادو",
                    metadata_schema={"type": "object", "properties": {}},
                )
            )
            await session.flush()


async def test_every_seeded_property_has_title(api: ApiEnv) -> None:
    response = await api.client.get("/api/v1/test-types", headers=api.a_headers)
    assert response.status_code == 200
    items = response.json()
    assert len(items) == 21
    for item in items:
        props = item["metadata_schema"].get("properties", {})
        for key, prop in props.items():
            title = prop.get("title")
            assert isinstance(title, str) and title.strip(), f"{item['code']}.{key} missing title"


async def test_titles_keep_schemas_valid(api: ApiEnv) -> None:
    response = await api.client.get("/api/v1/test-types", headers=api.a_headers)
    assert response.status_code == 200
    items = response.json()
    assert len(items) == 21
    for item in items:
        Draft202012Validator.check_schema(item["metadata_schema"])
