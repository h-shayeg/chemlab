import asyncio
import os
import secrets
from datetime import date

import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.context import Role, WorkspaceCtx
from app.core.uow import UnitOfWork
from app.modules.lab import sample_service
from app.modules.lab import service as lab_service
from app.modules.lab.models import Project, Sample, SampleCodeCounter
from app.modules.lab.schemas import ProjectIn, SampleIn, SampleOut
from app.modules.workspaces.models import User, Workspace, WorkspaceMember
from app.modules.workspaces.schemas import TelegramUserIn
from app.modules.workspaces.service import sign_in


@pytest.mark.asyncio
async def test_twenty_parallel_creates_get_b1_to_b20() -> None:
    test_db_url = os.environ.get("TEST_DATABASE_URL")
    if not test_db_url:
        pytest.skip("TEST_DATABASE_URL is not set")

    telegram_id = 9_100_000_000 + secrets.randbelow(1_000_000)
    engine = create_async_engine(test_db_url, poolclass=NullPool)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    try:
        async with session_factory() as session:
            uow = UnitOfWork(session)
            signed_in = await sign_in(
                uow,
                TelegramUserIn(
                    telegram_id=telegram_id,
                    username="sample_concurrent",
                    first_name="Concurrent",
                ),
            )
            ctx = WorkspaceCtx(
                workspace_id=signed_in.workspaces[0].id,
                user_id=signed_in.user.id,
                role=Role.owner,
            )
            project = await lab_service.create_project(
                uow,
                ctx,
                ProjectIn(title="Concurrency Project"),
            )
            await session.commit()

        async def _create_one(index: int) -> SampleOut:
            async with session_factory() as session:
                uow = UnitOfWork(session)
                result = await sample_service.create_sample(
                    uow,
                    ctx,
                    SampleIn(
                        project_id=project.id,
                        code_prefix="Cu",
                        material_name=f"Batch {index}",
                        synthesis_date=date(2026, 12, 14),
                    ),
                )
                await session.commit()
                return result

        results = await asyncio.gather(*(_create_one(i) for i in range(20)))
        codes = [item.code for item in results]
        expected = {f"Cu-261214-B{n}" for n in range(1, 21)}
        assert len(codes) == 20
        assert set(codes) == expected
    finally:
        async with session_factory() as session:
            uid = await session.scalar(select(User.id).where(User.telegram_id == telegram_id))
            if uid is not None:
                ws_ids = list(
                    (
                        await session.scalars(
                            select(Workspace.id).where(Workspace.owner_user_id == uid)
                        )
                    ).all()
                )
                if ws_ids:
                    await session.execute(delete(Sample).where(Sample.workspace_id.in_(ws_ids)))
                    await session.execute(
                        delete(SampleCodeCounter).where(SampleCodeCounter.workspace_id.in_(ws_ids))
                    )
                    await session.execute(delete(Project).where(Project.workspace_id.in_(ws_ids)))
                await session.execute(delete(WorkspaceMember).where(WorkspaceMember.user_id == uid))
                await session.execute(delete(Workspace).where(Workspace.owner_user_id == uid))
                await session.execute(delete(User).where(User.id == uid))
                await session.commit()
        await engine.dispose()
