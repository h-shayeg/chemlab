import re

import httpx

from app.main import create_app

_HEX32_RE = re.compile(r"^[0-9a-f]{32}$")


async def test_request_id_generated_when_missing() -> None:
    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/healthz")
    assert resp.status_code == 200
    request_id = resp.headers.get("x-request-id")
    assert request_id is not None
    assert _HEX32_RE.fullmatch(request_id) is not None


async def test_request_id_echoed_when_valid() -> None:
    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/healthz", headers={"X-Request-ID": "req-123-ABC"})
    assert resp.status_code == 200
    assert resp.headers.get("x-request-id") == "req-123-ABC"


async def test_request_id_replaced_when_invalid() -> None:
    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/healthz", headers={"X-Request-ID": "bad id!"})
    assert resp.status_code == 200
    request_id = resp.headers.get("x-request-id")
    assert request_id is not None
    assert request_id != "bad id!"
    assert _HEX32_RE.fullmatch(request_id) is not None
