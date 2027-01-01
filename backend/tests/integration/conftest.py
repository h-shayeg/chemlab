import os
from collections.abc import AsyncIterator
from dataclasses import dataclass
from uuid import UUID

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.core.context import Role
from app.core.security import create_access_token
from app.core.uow import UnitOfWork, get_uow
from app.main import create_app
from app.modules.storage.provider import (
    InMemoryStorageProvider,
    get_optional_storage,
    get_storage,
)
from app.modules.workspaces import service as workspaces_service
from app.modules.workspaces.models import WorkspaceMember
from app.modules.workspaces.schemas import TelegramUserIn
from tests.fakes import FakeRedis


async def _noop_hit(key: str, limit: int, window_seconds: int = 60) -> None:
    return None


@dataclass(frozen=True)
class ApiEnv:
    client: AsyncClient
    a_user_id: UUID
    a_ws_id: UUID
    a_headers: dict[str, str]
    b_user_id: UUID
    b_ws_id: UUID
    b_headers: dict[str, str]
    storage: InMemoryStorageProvider
    _session: AsyncSession

    async def add_member(self, ws_id: UUID, user_id: UUID, role: Role) -> None:
        self._session.add(
            WorkspaceMember(
                workspace_id=ws_id,
                user_id=user_id,
                role=role.value,
            )
        )
        await self._session.flush()


@pytest.fixture(autouse=True)
def _require_test_db() -> None:
    if not os.environ.get("TEST_DATABASE_URL"):
        pytest.skip("TEST_DATABASE_URL is not set")


@pytest_asyncio.fixture(scope="function")
async def session() -> AsyncIterator[AsyncSession]:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as conn:
            trans = await conn.begin()
            async_session = AsyncSession(
                bind=conn,
                expire_on_commit=False,
                join_transaction_mode="create_savepoint",
            )
            try:
                yield async_session
            finally:
                await async_session.close()
                if trans.is_active:
                    await trans.rollback()
    finally:
        await engine.dispose()


@pytest.fixture
def uow(session: AsyncSession) -> UnitOfWork:
    return UnitOfWork(session)


@pytest_asyncio.fixture(scope="function")
async def api(
    session: AsyncSession,
    uow: UnitOfWork,
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncIterator[ApiEnv]:
    monkeypatch.setattr("app.core.ratelimit.hit", _noop_hit)
    monkeypatch.setattr(get_settings(), "required_channel_id", "")
    fake_redis = FakeRedis()
    monkeypatch.setattr("app.core.cache.get_redis", lambda: fake_redis)

    a_sign_in = await workspaces_service.sign_in(
        uow,
        TelegramUserIn(telegram_id=910101, first_name="Alice", username="alice_lab"),
    )
    b_sign_in = await workspaces_service.sign_in(
        uow,
        TelegramUserIn(telegram_id=910102, first_name="Bob", username="bob_lab"),
    )
    token_a, _ = create_access_token(a_sign_in.user.id, a_sign_in.user.telegram_id)
    token_b, _ = create_access_token(b_sign_in.user.id, b_sign_in.user.telegram_id)

    app = create_app()

    async def _override_get_uow() -> AsyncIterator[UnitOfWork]:
        yield uow

    app.dependency_overrides[get_uow] = _override_get_uow
    storage = InMemoryStorageProvider()
    app.dependency_overrides[get_storage] = lambda: storage
    app.dependency_overrides[get_optional_storage] = lambda: storage

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield ApiEnv(
            client=client,
            a_user_id=a_sign_in.user.id,
            a_ws_id=a_sign_in.workspaces[0].id,
            a_headers={"Authorization": f"Bearer {token_a}"},
            b_user_id=b_sign_in.user.id,
            b_ws_id=b_sign_in.workspaces[0].id,
            b_headers={"Authorization": f"Bearer {token_b}"},
            storage=storage,
            _session=session,
        )


from collections.abc import Iterator as _SettingsGuardIterator  # noqa: E402


@pytest.fixture(autouse=True)
def _settings_not_replaced() -> _SettingsGuardIterator[None]:
    before = get_settings()
    yield
    assert get_settings() is before, (
        "a test replaced the cached Settings; "
        "use monkeypatch.setattr(get_settings(), ...) instead of cache_clear()"
    )
