from redis.exceptions import RedisError


class FakeRedis:
    def __init__(self, *, fail: bool = False) -> None:
        self.data: dict[str, str] = {}
        self.ttls: dict[str, int | None] = {}
        self.fail: bool = fail

    def _check_fail(self) -> None:
        if self.fail:
            msg = "fake redis error"
            raise RedisError(msg)

    async def get(self, key: str) -> str | None:
        self._check_fail()
        return self.data.get(key)

    async def set(
        self,
        key: str,
        value: str | int,
        ex: int | None = None,
        nx: bool = False,
    ) -> bool | None:
        self._check_fail()
        if nx and key in self.data:
            return None
        self.data[key] = str(value)
        self.ttls[key] = ex
        return True

    async def delete(self, key: str) -> int:
        self._check_fail()
        return 0 if self.data.pop(key, None) is None else 1

    async def incr(self, key: str) -> int:
        self._check_fail()
        current = int(self.data.get(key, "0")) + 1
        self.data[key] = str(current)
        return current

    async def expire(self, key: str, seconds: int) -> bool:
        self._check_fail()
        if key not in self.data:
            return False
        self.ttls[key] = seconds
        return True


class FakeTelegram:
    def __init__(
        self,
        members: set[int] | None = None,
        *,
        error: Exception | None = None,
    ) -> None:
        self.members: set[int] = set(members) if members is not None else set()
        self.calls: int = 0
        self.error: Exception | None = error
        self.last_chat_id: int | str | None = None

    async def is_chat_member(self, chat_id: int | str, user_id: int) -> bool:
        self.last_chat_id = chat_id
        self.calls += 1
        if self.error is not None:
            raise self.error
        return user_id in self.members
