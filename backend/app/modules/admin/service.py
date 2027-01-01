"""The platform admin's view of the app: totals, users, limits and settings.

Nothing here reads lab records: an admin manages accounts, not anyone's notebook.
Payments are not part of it, because the app is free.
"""

from uuid import UUID

from app.core.config import get_settings
from app.core.dynamic import get_setting, set_setting
from app.core.errors import BadRequest
from app.core.logging import get_logger
from app.core.uow import UnitOfWork
from app.modules.admin.schemas import (
    AdminUserOut,
    AdminWorkspaceOut,
    AppSettingsIn,
    AppSettingsOut,
    StatsOut,
    WorkspaceLimitsIn,
)
from app.modules.billing import entitlements
from app.modules.lab import service as lab_service
from app.modules.workspaces import service as workspaces_service
from app.modules.workspaces import team_service
from app.modules.workspaces.schemas import UserWorkspace


def _audit(action: str, actor_id: UUID, **target: object) -> None:
    get_logger().info("admin_action", action=action, admin_id=str(actor_id), **target)


async def stats(uow: UnitOfWork) -> StatsOut:
    users = await workspaces_service.user_totals(uow)
    records = await lab_service.count_records(uow)
    return StatsOut(**users.model_dump(), **records.model_dump())


async def _workspace_out(uow: UnitOfWork, workspace: UserWorkspace) -> AdminWorkspaceOut:
    own = await entitlements.overrides(uow, workspace.id)
    default = await entitlements.defaults(uow)
    override = (
        own.get_int(entitlements.STORAGE_QUOTA_BYTES)
        if entitlements.STORAGE_QUOTA_BYTES in own.values
        else None
    )
    return AdminWorkspaceOut(
        **workspace.model_dump(),
        storage_quota_bytes=default.get_int(entitlements.STORAGE_QUOTA_BYTES)
        if override is None
        else override,
        storage_quota_override_bytes=override,
        channel_gate_exempt=not own.get_bool(entitlements.CHANNEL_GATE_REQUIRED, default=True),
    )


async def user_detail(uow: UnitOfWork, user_id: UUID) -> AdminUserOut:
    user = await workspaces_service.get_user_summary(uow, user_id)
    workspaces = await workspaces_service.list_user_workspaces(uow, user_id)
    return AdminUserOut(
        user=user,
        invited_count=await workspaces_service.count_invited(uow, user_id),
        workspaces=[await _workspace_out(uow, workspace) for workspace in workspaces],
    )


async def set_blocked(uow: UnitOfWork, actor_id: UUID, user_id: UUID, blocked: bool) -> None:
    await workspaces_service.set_blocked(uow, actor_id, user_id, blocked)
    _audit("block" if blocked else "unblock", actor_id, user_id=str(user_id))


async def set_workspace_limits(
    uow: UnitOfWork, actor_id: UUID, workspace_id: UUID, data: WorkspaceLimitsIn
) -> None:
    kind = await workspaces_service.get_workspace_kind(uow, workspace_id)
    # The channel lock is decided per person, so freeing a team would free every member.
    if data.channel_gate_exempt and kind != "personal":
        raise BadRequest("Only a personal workspace can skip the channel lock")

    if data.storage_quota_bytes is None:
        await entitlements.remove_override(uow, workspace_id, entitlements.STORAGE_QUOTA_BYTES)
    else:
        await entitlements.set_override(
            uow,
            workspace_id,
            entitlements.STORAGE_QUOTA_BYTES,
            data.storage_quota_bytes,
            reason="admin panel",
            created_by=actor_id,
        )
    if data.channel_gate_exempt:
        await entitlements.set_override(
            uow,
            workspace_id,
            entitlements.CHANNEL_GATE_REQUIRED,
            False,
            reason="admin panel",
            created_by=actor_id,
        )
    else:
        await entitlements.remove_override(uow, workspace_id, entitlements.CHANNEL_GATE_REQUIRED)
    _audit(
        "workspace_limits",
        actor_id,
        workspace_id=str(workspace_id),
        **data.model_dump(),
    )


async def read_settings(uow: UnitOfWork) -> AppSettingsOut:
    default = await entitlements.defaults(uow)
    return AppSettingsOut(
        storage_quota_bytes=default.get_int(entitlements.STORAGE_QUOTA_BYTES),
        team_members_max=default.get_int(entitlements.MEMBERS_MAX),
        teams_per_user_max=await get_setting(
            uow, team_service.MAX_OWNED_TEAMS_KEY, team_service.DEFAULT_MAX_OWNED_TEAMS
        ),
        channel_gate_required=default.get_bool(entitlements.CHANNEL_GATE_REQUIRED, default=True),
        channel_configured=bool(get_settings().required_channel_id.strip()),
    )


async def write_settings(uow: UnitOfWork, actor_id: UUID, data: AppSettingsIn) -> None:
    await entitlements.set_default(uow, entitlements.STORAGE_QUOTA_BYTES, data.storage_quota_bytes)
    await entitlements.set_default(uow, entitlements.MEMBERS_MAX, data.team_members_max)
    await entitlements.set_default(
        uow, entitlements.CHANNEL_GATE_REQUIRED, data.channel_gate_required
    )
    await set_setting(uow, team_service.MAX_OWNED_TEAMS_KEY, data.teams_per_user_max)
    _audit("settings", actor_id, **data.model_dump())
