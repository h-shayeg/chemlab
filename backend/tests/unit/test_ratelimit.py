import pytest
from redis.exceptions import RedisError

from app.core import ratelimit
from app.core.errors import TooManyRequests


class _FakeRedis:
    def __init__(self) -> None:
        self.counts: dict[str, int] = {}
        self.expirations: dict[str, int] = {}

    async def incr(self, key: str) -> int:
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key]

    async def expire(self, key: str, seconds: int) -> bool:
        self.expirations[key] = seconds
        return True


class _FailingRedis:
    async def incr(self, key: str) -> int:
        raise RedisError("redis unavailable")

    async def expire(self, key: str, seconds: int) -> bool:
        raise RedisError("redis unavailable")


@pytest.mark.asyncio
async def test_ratelimit_blocks_above_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeRedis()
    monkeypatch.setattr("app.core.ratelimit.get_redis", lambda: fake)

    for _ in range(10):
        await ratelimit.hit("rl:test:user", limit=10)

    assert fake.expirations["rl:test:user"] == 60
    with pytest.raises(TooManyRequests):
        await ratelimit.hit("rl:test:user", limit=10)


@pytest.mark.asyncio
async def test_ratelimit_fails_open_on_redis_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.core.ratelimit.get_redis", _FailingRedis)
    await ratelimit.hit("rl:test:down", limit=1)
