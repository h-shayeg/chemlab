from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from uuid import UUID

import pytest
from sqlalchemy import update

from app.core import cache, dynamic
from app.core.config import get_settings
from app.core.errors import BadRequest, FeatureNotAvailable
from app.modules.billing import entitlements as ent
from app.modules.billing.models import PlanFeature, Subscription
from tests.fakes import FakeRedis, FakeTelegram

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.core.uow import UnitOfWork
    from tests.integration.conftest import ApiEnv

MIB = 1024**2
GIB = 1024**3


async def _subscribe(
    uow: UnitOfWork, ws_id: UUID, plan: str, *, days: int = 30, status: str = "active"
) -> None:
    now = datetime.now(UTC)
    uow.session.add(
        Subscription(
            workspace_id=ws_id,
            plan_code=plan,
            status=status,
            starts_at=now - timedelta(days=60),
            ends_at=now + timedelta(days=days),
        )
    )
    await uow.session.flush()
    ent.invalidate(uow, ws_id)
    await uow.commit()


async def _quota(uow: UnitOfWork, ws_id: UUID) -> int:
    return (await ent.load(uow, ws_id)).get_int(ent.STORAGE_QUOTA_BYTES)


async def test_free_workspace_keeps_what_it_had(api: ApiEnv, uow: UnitOfWork) -> None:
    free = await ent.load(uow, api.a_ws_id)

    assert free.get_int(ent.STORAGE_QUOTA_BYTES) == 500 * MIB
    assert free.get_int(ent.MEMBERS_MAX) == 30
    assert free.get_bool(ent.CHANNEL_GATE_REQUIRED) is True
    free.require(ent.REPORT_ENABLED)


async def test_plan_applies_only_while_the_subscription_runs(api: ApiEnv, uow: UnitOfWork) -> None:
    await _subscribe(uow, api.a_ws_id, "pro")
    # Past its end date, even though nothing has marked it expired yet.
    await _subscribe(uow, api.b_ws_id, "pro", days=-1)

    assert await _quota(uow, api.a_ws_id) == 20 * GIB
    assert await _quota(uow, api.b_ws_id) == 500 * MIB


async def test_undecided_value_falls_back_to_free(api: ApiEnv, uow: UnitOfWork) -> None:
    await _subscribe(uow, api.a_ws_id, "team")

    team = await ent.load(uow, api.a_ws_id)

    assert team.get_int(ent.STORAGE_QUOTA_BYTES) == 100 * GIB
    assert team.get_int(ent.MEMBERS_MAX) == 30
    assert team.get_int(ent.TOKENS_MONTHLY_GRANT) == 0


async def test_override_beats_the_plan(api: ApiEnv, uow: UnitOfWork) -> None:
    await _subscribe(uow, api.a_ws_id, "pro")
    await ent.set_override(uow, api.a_ws_id, ent.STORAGE_QUOTA_BYTES, 7, reason="test")
    await ent.set_override(uow, api.a_ws_id, ent.REPORT_ENABLED, False, reason="test")
    await uow.commit()

    own = await ent.load(uow, api.a_ws_id)

    assert own.get_int(ent.STORAGE_QUOTA_BYTES) == 7
    with pytest.raises(FeatureNotAvailable):
        own.require(ent.REPORT_ENABLED)
    assert await _quota(uow, api.b_ws_id) == 500 * MIB


async def test_expired_override_is_ignored(api: ApiEnv, uow: UnitOfWork) -> None:
    await ent.set_override(
        uow,
        api.a_ws_id,
        ent.STORAGE_QUOTA_BYTES,
        7,
        reason="test",
        expires_at=datetime.now(UTC) - timedelta(minutes=1),
    )

    assert await _quota(uow, api.a_ws_id) == 500 * MIB


async def test_cache_is_cleared_when_an_override_changes(
    api: ApiEnv, uow: UnitOfWork, session: AsyncSession
) -> None:
    assert await _quota(uow, api.a_ws_id) == 500 * MIB
    # An edit nobody announced is served from the cache until it expires.
    await session.execute(
        update(PlanFeature)
        .where(PlanFeature.plan_code == "free", PlanFeature.feature_key == ent.STORAGE_QUOTA_BYTES)
        .values(value=1)
    )
    assert await _quota(uow, api.a_ws_id) == 500 * MIB

    await ent.set_override(uow, api.a_ws_id, ent.STORAGE_QUOTA_BYTES, 7, reason="test")
    await uow.commit()
    assert await _quota(uow, api.a_ws_id) == 7

    await ent.remove_override(uow, api.a_ws_id, ent.STORAGE_QUOTA_BYTES)
    await uow.commit()
    assert await _quota(uow, api.a_ws_id) == 1


@pytest.mark.parametrize(
    ("key", "value"),
    [("no.such_feature", 1), (ent.STORAGE_QUOTA_BYTES, True), (ent.MEMBERS_MAX, -1)],
)
async def test_override_must_fit_the_feature(
    api: ApiEnv, uow: UnitOfWork, key: str, value: int
) -> None:
    with pytest.raises(BadRequest):
        await ent.set_override(uow, api.a_ws_id, key, value, reason="test")


async def test_redis_outage_reads_the_database(
    api: ApiEnv, uow: UnitOfWork, monkeypatch: pytest.MonkeyPatch
) -> None:
    broken = FakeRedis(fail=True)
    monkeypatch.setattr(cache, "get_redis", lambda: broken)

    assert await _quota(uow, api.a_ws_id) == 500 * MIB


async def test_paid_plan_passes_without_joining_the_channel(
    api: ApiEnv, uow: UnitOfWork, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "required_channel_id", "-100123456")
    redis = FakeRedis()
    monkeypatch.setattr("app.core.gate.get_redis", lambda: redis)
    monkeypatch.setattr("app.core.gate.get_telegram", lambda: FakeTelegram())
    url = f"/api/v1/w/{api.a_ws_id}/projects"

    resp = await api.client.get(url, headers=api.a_headers)
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "GATE_REQUIRED"

    await _subscribe(uow, api.a_ws_id, "pro")

    assert (await api.client.get(url, headers=api.a_headers)).status_code == 200
    gate = await api.client.get("/api/v1/me/gate", headers=api.a_headers)
    assert gate.json()["member"] is True
    other = await api.client.get(f"/api/v1/w/{api.b_ws_id}/projects", headers=api.b_headers)
    assert other.status_code == 403


async def test_setting_is_cached_until_changed(api: ApiEnv, uow: UnitOfWork) -> None:
    assert await dynamic.get_setting(uow, "gift.signup_tokens") == 30
    assert await dynamic.get_setting(uow, "no.such", 5) == 5

    await dynamic.set_setting(uow, "gift.signup_tokens", 40)
    await uow.commit()

    assert await dynamic.get_setting(uow, "gift.signup_tokens") == 40


async def test_flag_can_be_on_for_chosen_users_only(api: ApiEnv, uow: UnitOfWork) -> None:
    assert await dynamic.is_enabled(uow, "beta") is False

    await dynamic.set_flag(uow, "beta", enabled=False, allow_user_ids=[api.a_user_id])
    await uow.commit()
    assert await dynamic.is_enabled(uow, "beta", api.a_user_id) is True
    assert await dynamic.is_enabled(uow, "beta", api.b_user_id) is False

    await dynamic.set_flag(uow, "beta", enabled=True)
    await uow.commit()
    assert await dynamic.is_enabled(uow, "beta", api.b_user_id) is True
