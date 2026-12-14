import pytest

import app.core.uow as uow_mod


class FakeSession:
    def __init__(self, events: list[str]) -> None:
        self.events = events

    async def commit(self) -> None:
        self.events.append("commit")

    async def rollback(self) -> None:
        self.events.append("rollback")

    async def close(self) -> None:
        self.events.append("close")


async def test_uow_success_runs_callbacks_after_commit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    monkeypatch.setattr(uow_mod, "get_sessionmaker", lambda: lambda: FakeSession(events))

    async def cb() -> None:
        events.append("callback")

    async with uow_mod.uow() as unit:
        unit.after_commit(cb)

    assert events == ["commit", "callback", "close"]


async def test_uow_exception_rolls_back_and_skips_callbacks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    monkeypatch.setattr(uow_mod, "get_sessionmaker", lambda: lambda: FakeSession(events))

    async def cb() -> None:
        events.append("callback")

    with pytest.raises(RuntimeError, match="boom"):
        async with uow_mod.uow() as unit:
            unit.after_commit(cb)
            raise RuntimeError("boom")

    assert events == ["rollback", "close"]


async def test_uow_failing_callback_does_not_stop_others(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    monkeypatch.setattr(uow_mod, "get_sessionmaker", lambda: lambda: FakeSession(events))

    async def bad_cb() -> None:
        events.append("bad_cb")
        raise RuntimeError("callback failure")

    async def good_cb() -> None:
        events.append("good_cb")

    async with uow_mod.uow() as unit:
        unit.after_commit(bad_cb)
        unit.after_commit(good_cb)

    assert events == ["commit", "bad_cb", "good_cb", "close"]
