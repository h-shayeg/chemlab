import asyncio
import os
import secrets

import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.uow import UnitOfWork
from app.modules.workspaces.models import User, Workspace, WorkspaceMember
from app.modules.workspaces.schemas import SignInOut, TelegramUserIn
from app.modules.workspaces.service import list_workspaces, sign_in


@pytest.mark.asyncio
async def test_concurrent_sign_in_creates_single_personal_workspace() -> None:
    test_db_url = os.environ.get("TEST_DATABASE_URL")
    if not test_db_url:
        pytest.skip("TEST_DATABASE_URL is not set")

    telegram_id = 9_000_000_000 + secrets.randbelow(1_000_000)
    data = TelegramUserIn(
        telegram_id=telegram_id,
        username="concurrent_user",
        first_name="Concurrent",
        last_name=None,
        language_code="fa",
    )

    engine = create_async_engine(test_db_url)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def _do_sign_in() -> SignInOut:
        async with session_factory() as session:
            uow = UnitOfWork(session)
            result = await sign_in(uow, data)
            await session.commit()
            return result

    try:
        r1, r2 = await asyncio.gather(_do_sign_in(), _do_sign_in())
        assert r1.user.id == r2.user.id

        async with session_factory() as session:
            workspaces = await list_workspaces(UnitOfWork(session), r1.user.id)
        assert len(workspaces) == 1
    finally:
        async with session_factory() as session:
            user_obj = await session.scalar(select(User).where(User.telegram_id == telegram_id))
            if user_obj is not None:
                workspaces = await list_workspaces(UnitOfWork(session), user_obj.id)
                await session.execute(
                    delete(WorkspaceMember).where(WorkspaceMember.user_id == user_obj.id)
                )
                for ws in workspaces:
                    ws_obj = await session.get(Workspace, ws.id)
                    if ws_obj is not None:
                        await session.delete(ws_obj)
                await session.delete(user_obj)
                await session.commit()
        await engine.dispose()
