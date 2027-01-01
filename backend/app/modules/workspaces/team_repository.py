from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.context import Role
from app.modules.workspaces.models import User, Workspace, WorkspaceInvite, WorkspaceMember


async def get_workspace(session: AsyncSession, workspace_id: UUID) -> Workspace | None:
    return await session.get(Workspace, workspace_id, populate_existing=True)


async def lock_workspace(session: AsyncSession, workspace_id: UUID) -> None:
    """Serialize membership changes of one workspace until the transaction ends."""
    await session.execute(
        select(Workspace.id).where(Workspace.id == workspace_id).with_for_update(key_share=True)
    )


async def lock_user(session: AsyncSession, user_id: UUID) -> None:
    await session.execute(select(User.id).where(User.id == user_id).with_for_update(key_share=True))


async def count_owned_teams(session: AsyncSession, user_id: UUID) -> int:
    stmt = (
        select(func.count())
        .select_from(Workspace)
        .where(Workspace.owner_user_id == user_id, Workspace.kind == "team")
    )
    return (await session.execute(stmt)).scalar_one()


async def insert_team(session: AsyncSession, owner_id: UUID, name: str) -> Workspace:
    workspace = Workspace(name=name, kind="team", owner_user_id=owner_id)
    session.add(workspace)
    await session.flush()
    return workspace


async def rename(session: AsyncSession, workspace_id: UUID, name: str) -> None:
    await session.execute(update(Workspace).where(Workspace.id == workspace_id).values(name=name))


async def list_members(session: AsyncSession, workspace_id: UUID) -> list[tuple[User, Role]]:
    stmt = (
        select(User, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.user_id == User.id)
        .where(WorkspaceMember.workspace_id == workspace_id)
        .order_by(WorkspaceMember.created_at, User.id)
    )
    return [(user, Role(role)) for user, role in await session.execute(stmt)]


async def count_members(session: AsyncSession, workspace_id: UUID) -> int:
    stmt = (
        select(func.count())
        .select_from(WorkspaceMember)
        .where(WorkspaceMember.workspace_id == workspace_id)
    )
    return (await session.execute(stmt)).scalar_one()


async def set_role(session: AsyncSession, workspace_id: UUID, user_id: UUID, role: Role) -> None:
    await session.execute(
        update(WorkspaceMember)
        .where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user_id,
        )
        .values(role=role.value)
    )


async def delete_member(session: AsyncSession, workspace_id: UUID, user_id: UUID) -> None:
    await session.execute(
        delete(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user_id,
        )
    )


async def insert_invite(session: AsyncSession, invite: WorkspaceInvite) -> WorkspaceInvite:
    session.add(invite)
    await session.flush()
    await session.refresh(invite)
    return invite


async def get_invite_by_hash(session: AsyncSession, token_hash: str) -> WorkspaceInvite | None:
    stmt = (
        select(WorkspaceInvite)
        .where(WorkspaceInvite.token_hash == token_hash)
        .execution_options(populate_existing=True)
    )
    return (await session.execute(stmt)).scalar_one_or_none()


async def list_pending_invites(
    session: AsyncSession, workspace_id: UUID, now: datetime
) -> list[WorkspaceInvite]:
    stmt = (
        select(WorkspaceInvite)
        .where(
            WorkspaceInvite.workspace_id == workspace_id,
            WorkspaceInvite.used_at.is_(None),
            WorkspaceInvite.expires_at > now,
        )
        .order_by(WorkspaceInvite.created_at.desc(), WorkspaceInvite.id.desc())
    )
    return list((await session.execute(stmt)).scalars())


async def delete_pending_invite(session: AsyncSession, workspace_id: UUID, invite_id: UUID) -> bool:
    stmt = (
        delete(WorkspaceInvite)
        .where(
            WorkspaceInvite.workspace_id == workspace_id,
            WorkspaceInvite.id == invite_id,
            WorkspaceInvite.used_at.is_(None),
        )
        .returning(WorkspaceInvite.id)
    )
    return (await session.execute(stmt)).first() is not None


async def delete_pending_invites_by(
    session: AsyncSession, workspace_id: UUID, creator_id: UUID
) -> None:
    await session.execute(
        delete(WorkspaceInvite).where(
            WorkspaceInvite.workspace_id == workspace_id,
            WorkspaceInvite.created_by == creator_id,
            WorkspaceInvite.used_at.is_(None),
        )
    )


async def delete_all_pending_invites_by(session: AsyncSession, creator_id: UUID) -> None:
    await session.execute(
        delete(WorkspaceInvite).where(
            WorkspaceInvite.created_by == creator_id,
            WorkspaceInvite.used_at.is_(None),
        )
    )
