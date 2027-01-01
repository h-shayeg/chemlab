from uuid import UUID

from fastapi import APIRouter

from app.api.deps import GateDep, WorkspaceCtxDep
from app.core.security import CurrentUserDep
from app.core.uow import UowDep
from app.modules.workspaces import team_service
from app.modules.workspaces.schemas import WorkspaceOut
from app.modules.workspaces.team_schemas import (
    InvitePreviewOut,
    InviteTokenIn,
    MemberPatch,
    MembersOut,
    TeamIn,
    TeamInviteCreatedOut,
    TeamInviteIn,
    TeamInviteOut,
)

router = APIRouter(tags=["teams"], dependencies=[GateDep])


@router.post("/workspaces", response_model=WorkspaceOut, status_code=201)
async def create_team(data: TeamIn, user: CurrentUserDep, uow: UowDep) -> WorkspaceOut:
    return await team_service.create_team(uow, user.user_id, data.name)


@router.patch("/w/{ws}", response_model=WorkspaceOut)
async def rename_team(data: TeamIn, ctx: WorkspaceCtxDep, uow: UowDep) -> WorkspaceOut:
    return await team_service.rename_team(uow, ctx, data.name)


@router.get("/w/{ws}/members", response_model=MembersOut)
async def list_members(ctx: WorkspaceCtxDep, uow: UowDep) -> MembersOut:
    return await team_service.list_members(uow, ctx)


@router.patch("/w/{ws}/members/{user_id}", status_code=204)
async def change_role(user_id: UUID, data: MemberPatch, ctx: WorkspaceCtxDep, uow: UowDep) -> None:
    await team_service.change_role(uow, ctx, user_id, data.role)


@router.delete("/w/{ws}/members/{user_id}", status_code=204)
async def remove_member(user_id: UUID, ctx: WorkspaceCtxDep, uow: UowDep) -> None:
    await team_service.remove_member(uow, ctx, user_id)


@router.get("/w/{ws}/invites", response_model=list[TeamInviteOut])
async def list_invites(ctx: WorkspaceCtxDep, uow: UowDep) -> list[TeamInviteOut]:
    return await team_service.list_invites(uow, ctx)


@router.post("/w/{ws}/invites", response_model=TeamInviteCreatedOut, status_code=201)
async def create_invite(
    data: TeamInviteIn, ctx: WorkspaceCtxDep, uow: UowDep
) -> TeamInviteCreatedOut:
    return await team_service.create_invite(uow, ctx, data.role)


@router.delete("/w/{ws}/invites/{invite_id}", status_code=204)
async def revoke_invite(invite_id: UUID, ctx: WorkspaceCtxDep, uow: UowDep) -> None:
    await team_service.revoke_invite(uow, ctx, invite_id)


# The token travels in the body, so it does not end up in request logs.
@router.post("/invites/preview", response_model=InvitePreviewOut)
async def preview_invite(
    data: InviteTokenIn, user: CurrentUserDep, uow: UowDep
) -> InvitePreviewOut:
    return await team_service.preview_invite(uow, user.user_id, data.token)


@router.post("/invites/accept", response_model=WorkspaceOut)
async def accept_invite(data: InviteTokenIn, user: CurrentUserDep, uow: UowDep) -> WorkspaceOut:
    return await team_service.accept_invite(uow, user.user_id, data.token)
