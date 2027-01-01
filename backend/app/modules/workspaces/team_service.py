"""Team workspaces: creating them, their members and the invite links.

Who may manage whom: the owner manages everyone else, an admin manages members
and viewers. The owner cannot be changed, removed or leave.
"""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.core.config import get_settings
from app.core.context import Role, WorkspaceCtx
from app.core.dynamic import get_setting
from app.core.errors import (
    BadRequest,
    Conflict,
    Forbidden,
    NotConfigured,
    NotFound,
    QuotaExceeded,
    Unauthorized,
)
from app.core.logging import get_logger
from app.core.uow import UnitOfWork
from app.modules.billing import entitlements
from app.modules.workspaces import repository, team_repository
from app.modules.workspaces.models import User, Workspace, WorkspaceInvite
from app.modules.workspaces.schemas import WorkspaceOut
from app.modules.workspaces.service import load_ctx
from app.modules.workspaces.team_schemas import (
    InvitePreviewOut,
    MemberOut,
    MembersOut,
    TeamInviteCreatedOut,
    TeamInviteOut,
)

# An app_settings row: how many team workspaces one person may own. Each one has
# its own storage quota, so this also bounds what one account can store.
MAX_OWNED_TEAMS_KEY = "teams.max_owned"
DEFAULT_MAX_OWNED_TEAMS = 3
INVITE_TTL = timedelta(days=7)
MAX_PENDING_INVITES = 50

_INVALID_INVITE = "This invite is no longer valid"


def can_manage(actor: Role, target: Role) -> bool:
    if actor == Role.owner:
        return target != Role.owner
    return actor == Role.admin and target in (Role.member, Role.viewer)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def _active_user(uow: UnitOfWork, user_id: UUID) -> User:
    user = await repository.get_user(uow.session, user_id)
    if user is None:
        raise Unauthorized("User not found")
    if user.is_blocked:
        raise Forbidden("User is blocked")
    return user


async def _team(uow: UnitOfWork, workspace_id: UUID) -> Workspace:
    workspace = await team_repository.get_workspace(uow.session, workspace_id)
    if workspace is None:
        raise NotFound("Workspace not found")
    if workspace.kind != "team":
        raise BadRequest("A personal workspace cannot be shared")
    return workspace


async def _locked_ctx(uow: UnitOfWork, ctx: WorkspaceCtx) -> WorkspaceCtx:
    """The caller's role read again under the lock, so a demotion just made counts."""
    await team_repository.lock_workspace(uow.session, ctx.workspace_id)
    return await load_ctx(uow, ctx.workspace_id, ctx.user_id)


async def _members_limit(uow: UnitOfWork, workspace_id: UUID) -> int:
    return (await entitlements.load(uow, workspace_id)).get_int(entitlements.MEMBERS_MAX)


async def _require_room(uow: UnitOfWork, workspace_id: UUID) -> None:
    limit = await _members_limit(uow, workspace_id)
    if await team_repository.count_members(uow.session, workspace_id) >= limit:
        raise QuotaExceeded("This team is full", extra={"limit": limit})


async def create_team(uow: UnitOfWork, user_id: UUID, name: str) -> WorkspaceOut:
    await _active_user(uow, user_id)
    limit = await get_setting(uow, MAX_OWNED_TEAMS_KEY, DEFAULT_MAX_OWNED_TEAMS)
    await team_repository.lock_user(uow.session, user_id)
    if await team_repository.count_owned_teams(uow.session, user_id) >= limit:
        raise QuotaExceeded("You cannot own more teams", extra={"limit": limit})
    workspace = await team_repository.insert_team(uow.session, user_id, name)
    await repository.add_member(uow.session, workspace.id, user_id, Role.owner)
    return WorkspaceOut(id=workspace.id, name=name, kind="team", role=Role.owner)


async def rename_team(uow: UnitOfWork, ctx: WorkspaceCtx, name: str) -> WorkspaceOut:
    ctx.require(Role.admin)
    await _team(uow, ctx.workspace_id)
    await team_repository.rename(uow.session, ctx.workspace_id, name)
    return WorkspaceOut(id=ctx.workspace_id, name=name, kind="team", role=ctx.role)


async def list_members(uow: UnitOfWork, ctx: WorkspaceCtx) -> MembersOut:
    ctx.require(Role.viewer)
    rows = await team_repository.list_members(uow.session, ctx.workspace_id)
    return MembersOut(
        items=[
            MemberOut(
                user_id=user.id,
                first_name=user.first_name,
                last_name=user.last_name,
                username=user.username,
                role=role,
            )
            for user, role in rows
        ],
        limit=await _members_limit(uow, ctx.workspace_id),
    )


async def _target_role(uow: UnitOfWork, ctx: WorkspaceCtx, user_id: UUID) -> Role:
    role = await repository.get_role(uow.session, ctx.workspace_id, user_id)
    if role is None:
        raise NotFound("Member not found")
    return role


async def change_role(uow: UnitOfWork, ctx: WorkspaceCtx, user_id: UUID, role: Role) -> None:
    ctx = await _locked_ctx(uow, ctx)
    ctx.require(Role.admin)
    current = await _target_role(uow, ctx, user_id)
    if not (can_manage(ctx.role, current) and can_manage(ctx.role, role)):
        raise Forbidden("You cannot give or take this role")
    if role == current:
        return
    await team_repository.set_role(uow.session, ctx.workspace_id, user_id, role)
    # Links made with the old role must not outlive it.
    await team_repository.delete_pending_invites_by(uow.session, ctx.workspace_id, user_id)


async def remove_member(uow: UnitOfWork, ctx: WorkspaceCtx, user_id: UUID) -> None:
    """Remove someone, or leave the team when `user_id` is the caller."""
    ctx = await _locked_ctx(uow, ctx)
    if user_id == ctx.user_id:
        if ctx.role == Role.owner:
            raise Conflict("The owner cannot leave the team")
    else:
        ctx.require(Role.admin)
        if not can_manage(ctx.role, await _target_role(uow, ctx, user_id)):
            raise Forbidden("You cannot remove this member")
    await team_repository.delete_member(uow.session, ctx.workspace_id, user_id)
    await team_repository.delete_pending_invites_by(uow.session, ctx.workspace_id, user_id)


async def create_invite(uow: UnitOfWork, ctx: WorkspaceCtx, role: Role) -> TeamInviteCreatedOut:
    ctx = await _locked_ctx(uow, ctx)
    ctx.require(Role.admin)
    await _team(uow, ctx.workspace_id)
    if not can_manage(ctx.role, role):
        raise Forbidden("You cannot invite with this role")
    username = get_settings().bot_username
    if not username:
        get_logger().error("invite_link_not_configured", setting="TELEGRAM_BOT_USERNAME")
        raise NotConfigured("Invite links are not configured")
    await _require_room(uow, ctx.workspace_id)
    now = datetime.now(UTC)
    pending = await team_repository.list_pending_invites(uow.session, ctx.workspace_id, now)
    if len(pending) >= MAX_PENDING_INVITES:
        raise QuotaExceeded("Too many unused invites", extra={"limit": MAX_PENDING_INVITES})

    token = secrets.token_urlsafe(24)
    invite = await team_repository.insert_invite(
        uow.session,
        WorkspaceInvite(
            workspace_id=ctx.workspace_id,
            token_hash=_hash(token),
            role=role.value,
            expires_at=now + INVITE_TTL,
            created_by=ctx.user_id,
        ),
    )
    return TeamInviteCreatedOut(
        id=invite.id,
        role=role,
        expires_at=invite.expires_at,
        link=f"https://t.me/{username}?start=inv_{token}",
    )


async def list_invites(uow: UnitOfWork, ctx: WorkspaceCtx) -> list[TeamInviteOut]:
    ctx.require(Role.admin)
    invites = await team_repository.list_pending_invites(
        uow.session, ctx.workspace_id, datetime.now(UTC)
    )
    return [
        TeamInviteOut(id=item.id, role=Role(item.role), expires_at=item.expires_at)
        for item in invites
    ]


async def revoke_invite(uow: UnitOfWork, ctx: WorkspaceCtx, invite_id: UUID) -> None:
    ctx.require(Role.admin)
    if not await team_repository.delete_pending_invite(uow.session, ctx.workspace_id, invite_id):
        raise NotFound("Invite not found")


async def _is_usable(uow: UnitOfWork, invite: WorkspaceInvite) -> bool:
    if invite.used_at is not None or invite.expires_at <= datetime.now(UTC):
        return False
    # Whoever made the link must still be allowed to give that role.
    creator = await repository.get_role(uow.session, invite.workspace_id, invite.created_by)
    return creator is not None and can_manage(creator, Role(invite.role))


async def _find_invite(uow: UnitOfWork, token: str) -> WorkspaceInvite:
    invite = await team_repository.get_invite_by_hash(uow.session, _hash(token))
    if invite is None:
        raise NotFound(_INVALID_INVITE)
    return invite


async def preview_invite(uow: UnitOfWork, user_id: UUID, token: str) -> InvitePreviewOut:
    await _active_user(uow, user_id)
    invite = await _find_invite(uow, token)
    own_role = await repository.get_role(uow.session, invite.workspace_id, user_id)
    if own_role is None and not await _is_usable(uow, invite):
        raise NotFound(_INVALID_INVITE)
    workspace = await _team(uow, invite.workspace_id)
    inviter = await repository.get_user(uow.session, invite.created_by)
    return InvitePreviewOut(
        workspace_name=workspace.name,
        role=own_role if own_role is not None else Role(invite.role),
        inviter_name=(inviter.first_name or inviter.username) if inviter else None,
        already_member=own_role is not None,
    )


async def accept_invite(uow: UnitOfWork, user_id: UUID, token: str) -> WorkspaceOut:
    await _active_user(uow, user_id)
    invite = await _find_invite(uow, token)
    await team_repository.lock_workspace(uow.session, invite.workspace_id)
    # Read again: someone else may have used the link while we waited for the lock.
    invite = await _find_invite(uow, token)
    workspace = await _team(uow, invite.workspace_id)

    role = await repository.get_role(uow.session, workspace.id, user_id)
    if role is None:
        # Someone already in the team does not use the link up.
        if not await _is_usable(uow, invite):
            raise NotFound(_INVALID_INVITE)
        await _require_room(uow, workspace.id)
        role = Role(invite.role)
        await repository.add_member(uow.session, workspace.id, user_id, role)
        invite.used_by = user_id
        invite.used_at = datetime.now(UTC)
        await uow.session.flush()
    return WorkspaceOut(id=workspace.id, name=workspace.name, kind=workspace.kind, role=role)
