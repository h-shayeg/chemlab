import importlib.util
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Protocol, cast
from uuid import UUID

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.uow import UnitOfWork, get_uow
from app.main import create_app
from app.modules.workspaces.models import User

BOT_TOKEN = "123456:INTEGRATION_TEST_TOKEN"


class BuildInitData(Protocol):
    def __call__(
        self,
        bot_token: str,
        user_id: int,
        first_name: str,
        username: str | None = None,
        auth_date: int | None = None,
        extra: dict[str, str] | None = None,
    ) -> str: ...


def _load_build_init_data() -> BuildInitData:
    script_path = Path(__file__).resolve().parents[2] / "scripts" / "make_init_data.py"
    spec = importlib.util.spec_from_file_location("make_init_data", script_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return cast(BuildInitData, module.__dict__["build_init_data"])


build_init_data = _load_build_init_data()


async def _noop_hit(key: str, limit: int, window_seconds: int = 60) -> None:
    return None


@pytest.mark.asyncio
async def test_auth_flow_and_errors(
    session: AsyncSession,
    uow: UnitOfWork,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.core.ratelimit.hit", _noop_hit)
    monkeypatch.setattr(get_settings(), "telegram_bot_token", BOT_TOKEN)

    app = create_app()

    async def _override_get_uow() -> AsyncIterator[UnitOfWork]:
        yield uow

    app.dependency_overrides[get_uow] = _override_get_uow

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        unauth_resp = await client.get("/api/v1/me")
        assert unauth_resp.status_code == 401
        assert "UNAUTHORIZED" in unauth_resp.text

        bad_resp = await client.post(
            "/api/v1/auth/telegram",
            json={"init_data": "auth_date=1&hash=invalid"},
        )
        assert bad_resp.status_code == 401
        assert "UNAUTHORIZED" in bad_resp.text

        init_data = build_init_data(BOT_TOKEN, 900101, "Hadi", "hadi_lab")
        sign_in_resp = await client.post(
            "/api/v1/auth/telegram",
            json={"init_data": init_data},
        )
        assert sign_in_resp.status_code == 200
        auth_body = sign_in_resp.json()
        assert auth_body["token_type"] == "bearer"
        assert isinstance(auth_body["access_token"], str)
        assert auth_body["access_token"]
        assert auth_body["expires_in"] == get_settings().jwt_ttl_minutes * 60
        assert len(auth_body["workspaces"]) == 1

        token = auth_body["access_token"]
        me_resp = await client.get(
            "/api/v1/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert me_resp.status_code == 200
        me_body = me_resp.json()
        assert me_body["user"]["id"] == auth_body["user"]["id"]
        assert len(me_body["workspaces"]) == 1

        user_id = UUID(str(auth_body["user"]["id"]))
        user = await session.get(User, user_id)
        assert user is not None
        user.is_blocked = True
        await session.flush()

        blocked_me = await client.get(
            "/api/v1/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert blocked_me.status_code == 403

        blocked_auth = await client.post(
            "/api/v1/auth/telegram",
            json={"init_data": init_data},
        )
        assert blocked_auth.status_code == 403
