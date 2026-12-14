from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_sessionmaker
from app.core.logging import get_logger

AfterCommit = Callable[[], Awaitable[None]]


class UnitOfWork:
    def __init__(self, session: AsyncSession) -> None:
        self.session: AsyncSession = session
        self._callbacks: list[AfterCommit] = []

    def after_commit(self, fn: AfterCommit) -> None:
        self._callbacks.append(fn)

    async def commit(self) -> None:
        await self.session.commit()
        callbacks = self._callbacks
        self._callbacks = []
        for fn in callbacks:
            try:
                await fn()
            except Exception:
                get_logger().exception("after_commit_failed")

    async def rollback(self) -> None:
        self._callbacks.clear()
        await self.session.rollback()


@asynccontextmanager
async def uow() -> AsyncIterator[UnitOfWork]:
    session = get_sessionmaker()()
    unit = UnitOfWork(session)
    try:
        yield unit
        await unit.commit()
    except BaseException:
        await unit.rollback()
        raise
    finally:
        await session.close()


async def get_uow() -> AsyncIterator[UnitOfWork]:
    async with uow() as unit:
        yield unit


UowDep = Annotated[UnitOfWork, Depends(get_uow, scope="function")]
