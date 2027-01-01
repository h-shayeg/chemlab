from uuid import UUID

from sqlalchemy import func, select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.context import Role
from app.modules.workspaces.models import User, Workspace, WorkspaceMember
from app.modules.workspaces.schemas import TelegramUserIn


async def upsert_user(
    session: AsyncSession,
    data: TelegramUserIn,
    ref_code: str | None = None,
) -> User:
    referrer_id = None
    if ref_code is not None:
        referrer_id = select(User.id).where(User.ref_code == ref_code).scalar_subquery()
    stmt = (
        pg_insert(User)
        .values(
            # Not in set_ below: an existing user never gets or changes a referrer.
            referred_by_user_id=referrer_id,
            telegram_id=data.telegram_id,
            username=data.username,
            first_name=data.first_name,
            last_name=data.last_name,
            language_code=data.language_code,
            last_seen_at=func.now(),
        )
        .on_conflict_do_update(
            index_elements=[User.telegram_id],
            set_={
                "username": data.username,
                "first_name": data.first_name,
                "last_name": data.last_name,
                "language_code": data.language_code,
                "last_seen_at": func.now(),
            },
        )
        .returning(User)
    )
    result = await session.execute(stmt, execution_options={"populate_existing": True})
    return result.scalar_one()


async def insert_personal_workspace(
    session: AsyncSession,
    owner_id: UUID,
    name: str,
) -> Workspace | None:
    stmt = (
        pg_insert(Workspace)
        .values(
            name=name,
            kind="personal",
            owner_user_id=owner_id,
        )
        .on_conflict_do_nothing(
            index_elements=[Workspace.owner_user_id],
            index_where=text("kind = 'personal'"),
        )
        .returning(Workspace)
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def get_personal_workspace(
    session: AsyncSession,
    owner_id: UUID,
) -> Workspace | None:
    stmt = select(Workspace).where(
        Workspace.owner_user_id == owner_id,
        Workspace.kind == "personal",
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()


async def add_member(
    session: AsyncSession,
    workspace_id: UUID,
    user_id: UUID,
    role: Role,
) -> None:
    member = WorkspaceMember(
        workspace_id=workspace_id,
        user_id=user_id,
        role=role.value,
    )
    session.add(member)
    await session.flush()


async def get_role(
    session: AsyncSession,
    workspace_id: UUID,
    user_id: UUID,
) -> Role | None:
    stmt = select(WorkspaceMember.role).where(
        WorkspaceMember.workspace_id == workspace_id,
        WorkspaceMember.user_id == user_id,
    )
    result = await session.execute(stmt)
    raw = result.scalar_one_or_none()
    return Role(raw) if raw is not None else None


async def list_for_user(
    session: AsyncSession,
    user_id: UUID,
) -> list[tuple[Workspace, Role]]:
    stmt = (
        select(Workspace, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == user_id)
        # The personal workspace first: it is the one the app opens until another is chosen.
        .order_by(Workspace.kind != "personal", Workspace.created_at, Workspace.id)
    )
    result = await session.execute(stmt)
    return [(ws, Role(role)) for ws, role in result.all()]


async def get_user(session: AsyncSession, user_id: UUID) -> User | None:
    return await session.get(User, user_id)


async def count_referred(session: AsyncSession, user_id: UUID) -> int:
    stmt = select(func.count()).select_from(User).where(User.referred_by_user_id == user_id)
    return (await session.execute(stmt)).scalar_one()


async def list_ids_for_telegram(session: AsyncSession, telegram_id: int) -> list[UUID]:
    stmt = (
        select(WorkspaceMember.workspace_id)
        .join(User, User.id == WorkspaceMember.user_id)
        .where(User.telegram_id == telegram_id)
    )
    return list((await session.execute(stmt)).scalars())


async def lock_storage_used(session: AsyncSession, workspace_id: UUID) -> int:
    stmt = (
        select(Workspace.storage_used_bytes)
        .where(Workspace.id == workspace_id)
        # NO KEY UPDATE: rows that only reference the workspace are not blocked.
        .with_for_update(key_share=True)
    )
    return (await session.execute(stmt)).scalar_one()


async def add_storage_used(
    session: AsyncSession, workspace_id: UUID, size: int, quota: int
) -> bool:
    """Atomically count `size` more bytes; False when that would pass the quota."""
    stmt = (
        update(Workspace)
        .where(Workspace.id == workspace_id, Workspace.storage_used_bytes + size <= quota)
        .values(storage_used_bytes=Workspace.storage_used_bytes + size)
        .returning(Workspace.id)
    )
    return (await session.execute(stmt)).first() is not None


async def release_storage_used(session: AsyncSession, workspace_id: UUID, size: int) -> None:
    stmt = (
        update(Workspace)
        .where(Workspace.id == workspace_id)
        .values(storage_used_bytes=func.greatest(Workspace.storage_used_bytes - size, 0))
    )
    await session.execute(stmt)
