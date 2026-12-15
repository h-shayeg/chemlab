from collections.abc import Iterator
from uuid import uuid4

import pytest
from fastapi import APIRouter, FastAPI
from httpx import ASGITransport, AsyncClient

from app.core.config import get_settings
from app.core.gate import GateDep
from app.core.security import create_access_token
from app.main import create_app
from tests.fakes import FakeRedis, FakeTelegram


def _build_app() -> FastAPI:
    app = create_app()
    protected = APIRouter(dependencies=[GateDep])

    @protected.get("/protected")
    async def _protected() -> dict[str, bool]:
        return {"ok": True}

    app.include_router(protected, prefix="/api/v1")
    return app


@pytest.fixture
def gate_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[FakeRedis, FakeTelegram]]:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("JWT_SECRET", "test-secret-key-for-unit-tests-1234567890")
    monkeypatch.setenv("REQUIRED_CHANNEL_ID", "-100123456")
    monkeypatch.setenv("CHANNEL_URL", "https://t.me/test")
    get_settings.cache_clear()

    fake_redis = FakeRedis()
    fake_telegram = FakeTelegram()

    async def _noop_hit(*_args: object, **_kwargs: object) -> None:
        return None

    monkeypatch.setattr("app.core.ratelimit.hit", _noop_hit)
    monkeypatch.setattr("app.core.gate.get_redis", lambda: fake_redis)
    monkeypatch.setattr("app.core.gate.get_telegram", lambda: fake_telegram)
    try:
        yield fake_redis, fake_telegram
    finally:
        get_settings.cache_clear()


@pytest.mark.asyncio
async def test_gate_blocks_non_member(gate_env: tuple[FakeRedis, FakeTelegram]) -> None:
    del gate_env
    app = _build_app()
    token, _ = create_access_token(user_id=uuid4(), telegram_id=42)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get(
            "/api/v1/protected",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert resp.status_code == 403
    assert resp.json() == {
        "error": {
            "code": "GATE_REQUIRED",
            "message": "Join the channel first",
            "channel_url": "https://t.me/test",
        }
    }


@pytest.mark.asyncio
async def test_gate_allows_member(gate_env: tuple[FakeRedis, FakeTelegram]) -> None:
    _fake_redis, fake_telegram = gate_env
    fake_telegram.members.add(42)
    app = _build_app()
    token, _ = create_access_token(user_id=uuid4(), telegram_id=42)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.get(
            "/api/v1/protected",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert resp.status_code == 200
    assert resp.json() == {"ok": True}


@pytest.mark.asyncio
async def test_me_gate_endpoint(gate_env: tuple[FakeRedis, FakeTelegram]) -> None:
    fake_redis, fake_telegram = gate_env
    app = _build_app()
    token, _ = create_access_token(user_id=uuid4(), telegram_id=42)
    headers = {"Authorization": f"Bearer {token}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r1 = await client.get("/api/v1/me/gate", headers=headers)
        assert r1.status_code == 200
        assert r1.json() == {"member": False, "channel_url": "https://t.me/test"}
        assert fake_telegram.calls == 1

        fake_telegram.members.add(42)
        r2 = await client.get("/api/v1/me/gate", headers=headers)
        assert r2.status_code == 200
        assert r2.json() == {"member": False, "channel_url": "https://t.me/test"}
        assert fake_telegram.calls == 1

        r3 = await client.get("/api/v1/me/gate?refresh=1", headers=headers)
        assert r3.status_code == 200
        assert r3.json() == {"member": True, "channel_url": "https://t.me/test"}
        assert fake_telegram.calls == 2
        assert fake_redis.data["gate:42"] == "1"


@pytest.mark.asyncio
async def test_me_gate_refresh_passes_flag(
    gate_env: tuple[FakeRedis, FakeTelegram],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    del gate_env
    seen: list[tuple[int, bool]] = []

    async def _spy_is_member(telegram_id: int, refresh: bool = False) -> bool:
        seen.append((telegram_id, refresh))
        return True

    monkeypatch.setattr("app.core.gate.is_member", _spy_is_member)
    app = _build_app()
    token, _ = create_access_token(user_id=uuid4(), telegram_id=99)
    headers = {"Authorization": f"Bearer {token}"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r_default = await client.get("/api/v1/me/gate", headers=headers)
        r_refresh = await client.get("/api/v1/me/gate?refresh=1", headers=headers)

    assert r_default.status_code == 200
    assert r_refresh.status_code == 200
    assert r_refresh.json() == {"member": True, "channel_url": "https://t.me/test"}
    assert seen == [(99, False), (99, True)]
