import pytest

from app.core import gate
from app.core.config import Settings
from app.core.telegram import is_member_status, parse_chat_id
from tests.fakes import FakeRedis, FakeTelegram


def _settings(
    *,
    channel_id: str = "-100123456",
    channel_url: str = "https://t.me/test",
) -> Settings:
    return Settings(
        app_env="test",
        required_channel_id=channel_id,
        channel_url=channel_url,
    )


def _wire(
    monkeypatch: pytest.MonkeyPatch,
    redis: FakeRedis,
    telegram: FakeTelegram,
    *,
    channel_id: str = "-100123456",
) -> None:
    cfg = _settings(channel_id=channel_id)
    monkeypatch.setattr(gate, "get_settings", lambda: cfg)
    monkeypatch.setattr(gate, "get_redis", lambda: redis)
    monkeypatch.setattr(gate, "get_telegram", lambda: telegram)


@pytest.mark.asyncio
async def test_gate_off_returns_true_without_calls(monkeypatch: pytest.MonkeyPatch) -> None:
    redis = FakeRedis()
    tg = FakeTelegram()
    _wire(monkeypatch, redis, tg, channel_id="")

    assert await gate.is_member(101) is True
    assert tg.calls == 0
    assert redis.data == {}


@pytest.mark.asyncio
async def test_member_miss_caches_and_hits(monkeypatch: pytest.MonkeyPatch) -> None:
    redis = FakeRedis()
    tg = FakeTelegram(members={101})
    _wire(monkeypatch, redis, tg)

    assert await gate.is_member(101) is True
    assert tg.calls == 1
    assert tg.last_chat_id == -100123456
    assert redis.data["gate:101"] == "1"
    assert redis.ttls["gate:101"] == 900

    assert await gate.is_member(101) is True
    assert tg.calls == 1


@pytest.mark.asyncio
async def test_non_member_cached_for_60s(monkeypatch: pytest.MonkeyPatch) -> None:
    redis = FakeRedis()
    tg = FakeTelegram(members=set())
    _wire(monkeypatch, redis, tg)

    assert await gate.is_member(202) is False
    assert tg.calls == 1
    assert redis.data["gate:202"] == "0"
    assert redis.ttls["gate:202"] == 60

    assert await gate.is_member(202) is False
    assert tg.calls == 1


@pytest.mark.asyncio
async def test_telegram_error_fails_open_for_60s(monkeypatch: pytest.MonkeyPatch) -> None:
    redis = FakeRedis()
    tg = FakeTelegram(error=RuntimeError("telegram unavailable"))
    _wire(monkeypatch, redis, tg)

    assert await gate.is_member(303) is True
    assert tg.calls == 1
    assert redis.data["gate:303"] == "1"
    assert redis.ttls["gate:303"] == 60


@pytest.mark.asyncio
async def test_redis_error_still_asks_telegram(monkeypatch: pytest.MonkeyPatch) -> None:
    redis = FakeRedis(fail=True)
    tg = FakeTelegram(members={404})
    _wire(monkeypatch, redis, tg)

    assert await gate.is_member(404) is True
    assert await gate.is_member(405) is False
    assert await gate.is_member(404, refresh=True) is True
    assert tg.calls == 3


@pytest.mark.asyncio
async def test_refresh_bypasses_once_then_throttles(monkeypatch: pytest.MonkeyPatch) -> None:
    redis = FakeRedis()
    tg = FakeTelegram(members=set())
    _wire(monkeypatch, redis, tg)

    assert await gate.is_member(505) is False
    assert tg.calls == 1

    tg.members.add(505)
    assert await gate.is_member(505, refresh=True) is True
    assert tg.calls == 2
    assert redis.data["gate:505"] == "1"
    assert redis.ttls["gate:refresh:505"] == 30

    tg.members.remove(505)
    assert await gate.is_member(505, refresh=True) is True
    assert tg.calls == 2


@pytest.mark.asyncio
async def test_set_member_writes_both_values(monkeypatch: pytest.MonkeyPatch) -> None:
    redis = FakeRedis()
    tg = FakeTelegram()
    _wire(monkeypatch, redis, tg)

    await gate.set_member(606, True)
    assert redis.data["gate:606"] == "1"
    assert redis.ttls["gate:606"] == 900

    await gate.set_member(606, False)
    assert redis.data["gate:606"] == "0"
    assert redis.ttls["gate:606"] == 60


@pytest.mark.parametrize(
    ("status", "restricted_member", "expected"),
    [
        ("creator", None, True),
        ("administrator", None, True),
        ("member", None, True),
        ("restricted", True, True),
        ("restricted", False, False),
        ("restricted", None, False),
        ("left", None, False),
        ("kicked", None, False),
        ("unknown", None, False),
    ],
)
def test_is_member_status(
    status: str,
    restricted_member: bool | None,
    expected: bool,
) -> None:
    assert is_member_status(status, restricted_member) is expected


def test_parse_chat_id() -> None:
    assert parse_chat_id("-100123456") == -100123456
    assert parse_chat_id("@chemlab_channel") == "@chemlab_channel"
