from typing import Any
from uuid import UUID

import pytest

from app.core.config import get_settings
from tests.integration.conftest import ApiEnv


@pytest.fixture(autouse=True)
def bot_username(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "telegram_bot_username", "chemlab_test_bot")


async def _sample(api: ApiEnv, name: str = "Cu2O") -> dict[str, Any]:
    project = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/projects", json={"title": "P"}, headers=api.a_headers
    )
    resp = await api.client.post(
        f"/api/v1/w/{api.a_ws_id}/samples",
        json={
            "project_id": project.json()["id"],
            "code_prefix": "Cu",
            "material_name": name,
            "synthesis_date": "2026-12-14",
        },
        headers=api.a_headers,
    )
    assert resp.status_code == 201
    return dict(resp.json())


def _base(api: ApiEnv, sample_id: str, ws_id: UUID | None = None) -> str:
    return f"/api/v1/w/{ws_id or api.a_ws_id}/samples/{sample_id}"


@pytest.mark.asyncio
async def test_member_resolves_the_code_and_others_get_404(api: ApiEnv) -> None:
    sample = await _sample(api)
    url = f"/api/v1/qr/{sample['qr_token']}"

    mine = await api.client.get(url, headers=api.a_headers)
    assert mine.status_code == 200
    assert mine.json() == {"workspace_id": str(api.a_ws_id), "sample_id": sample["id"]}

    theirs = await api.client.get(url, headers=api.b_headers)
    missing = await api.client.get("/api/v1/qr/AAAAAAAAAAAA", headers=api.a_headers)
    assert theirs.status_code == missing.status_code == 404
    assert theirs.json()["error"]["message"] == missing.json()["error"]["message"]

    assert (await api.client.get(url)).status_code == 401


@pytest.mark.asyncio
async def test_deleted_sample_no_longer_resolves(api: ApiEnv) -> None:
    sample = await _sample(api)
    await api.client.delete(_base(api, sample["id"]), headers=api.a_headers)

    resp = await api.client.get(f"/api/v1/qr/{sample['qr_token']}", headers=api.a_headers)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_image_in_both_formats(api: ApiEnv) -> None:
    sample = await _sample(api)
    url = f"{_base(api, sample['id'])}/qr"

    svg = await api.client.get(url, headers=api.a_headers)
    assert svg.headers["content-type"].startswith("image/svg+xml")
    assert svg.text.startswith("<svg")
    png = await api.client.get(url, params={"format": "png"}, headers=api.a_headers)
    assert png.content.startswith(b"\x89PNG")

    other = _base(api, sample["id"], api.b_ws_id)
    assert (await api.client.get(f"{other}/qr", headers=api.b_headers)).status_code == 404
    assert (await api.client.get(f"{other}/label-link", headers=api.b_headers)).status_code == 404


@pytest.mark.asyncio
async def test_label_link_opens_without_a_session(api: ApiEnv) -> None:
    sample = await _sample(api, name="<b>x</b>")
    link = await api.client.get(f"{_base(api, sample['id'])}/label-link", headers=api.a_headers)

    page = await api.client.get(link.json()["path"])

    assert page.status_code == 200
    assert sample["code"] in page.text
    assert "&lt;b&gt;x&lt;/b&gt;" in page.text
    assert page.headers["cache-control"] == "no-store"


@pytest.mark.asyncio
async def test_label_token_and_access_token_are_not_interchangeable(api: ApiEnv) -> None:
    sample = await _sample(api)
    link = await api.client.get(f"{_base(api, sample['id'])}/label-link", headers=api.a_headers)
    label_token = link.json()["path"].split("t=")[1]

    as_access = await api.client.get(
        f"/api/v1/qr/{sample['qr_token']}",
        headers={"Authorization": f"Bearer {label_token}"},
    )
    access_token = api.a_headers["Authorization"].removeprefix("Bearer ")
    as_label = await api.client.get("/api/v1/labels", params={"t": access_token})

    assert as_access.status_code == 401
    assert as_label.status_code == 401
    assert "text/html" in as_label.headers["content-type"]


@pytest.mark.asyncio
async def test_without_bot_username_the_image_is_503(
    api: ApiEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    sample = await _sample(api)
    monkeypatch.setattr(get_settings(), "telegram_bot_username", "")
    url = _base(api, sample["id"])

    assert (await api.client.get(f"{url}/qr", headers=api.a_headers)).status_code == 503
    assert (await api.client.get(f"{url}/label-link", headers=api.a_headers)).status_code == 503
