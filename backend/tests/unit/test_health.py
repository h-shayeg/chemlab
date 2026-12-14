import httpx
import pytest

from app.core import health
from app.main import create_app


async def _true() -> bool:
    return True


async def _false() -> bool:
    return False


def _client() -> httpx.AsyncClient:
    transport = httpx.ASGITransport(app=create_app())
    return httpx.AsyncClient(transport=transport, base_url="http://test")


async def test_healthz() -> None:
    async with _client() as c:
        r = await c.get("/api/v1/healthz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


async def test_readyz_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(health.db, "check_db", _true)
    monkeypatch.setattr(health.redis, "check_redis", _true)
    async with _client() as c:
        r = await c.get("/api/v1/readyz")
    assert r.status_code == 200
    assert r.json() == {"db": "ok", "redis": "ok"}


async def test_readyz_fail(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(health.db, "check_db", _true)
    monkeypatch.setattr(health.redis, "check_redis", _false)
    async with _client() as c:
        r = await c.get("/api/v1/readyz")
    assert r.status_code == 503
    assert r.json() == {"db": "ok", "redis": "fail"}
