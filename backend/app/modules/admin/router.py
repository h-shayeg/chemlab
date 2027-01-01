from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.pagination import Page, clamp_limit
from app.core.security import CurrentUser, CurrentUserDep
from app.core.uow import UowDep
from app.modules.admin import service
from app.modules.admin.schemas import (
    AdminUserOut,
    AppSettingsIn,
    AppSettingsOut,
    BlockedIn,
    StatsOut,
    WorkspaceLimitsIn,
)
from app.modules.workspaces import service as workspaces_service
from app.modules.workspaces.schemas import UserSummary


async def require_admin(user: CurrentUserDep, uow: UowDep) -> CurrentUser:
    await workspaces_service.require_platform_admin(uow, user.user_id)
    return user


AdminDep = Annotated[CurrentUser, Depends(require_admin)]

# On the router, so that no route added later can be left open by mistake.
router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/stats", response_model=StatsOut)
async def get_stats(uow: UowDep) -> StatsOut:
    return await service.stats(uow)


@router.get("/users", response_model=Page[UserSummary])
async def list_users(
    uow: UowDep,
    q: Annotated[str, Query(max_length=64, pattern=r"^[^\x00]*$")] = "",
    limit: int | None = None,
    cursor: str | None = None,
) -> Page[UserSummary]:
    return await workspaces_service.search_users(uow, q, clamp_limit(limit), cursor)


@router.get("/users/{user_id}", response_model=AdminUserOut)
async def get_user(user_id: UUID, uow: UowDep) -> AdminUserOut:
    return await service.user_detail(uow, user_id)


@router.put("/users/{user_id}/blocked", status_code=204)
async def set_blocked(user_id: UUID, data: BlockedIn, admin: AdminDep, uow: UowDep) -> None:
    await service.set_blocked(uow, admin.user_id, user_id, data.blocked)


@router.put("/workspaces/{workspace_id}/limits", status_code=204)
async def set_workspace_limits(
    workspace_id: UUID, data: WorkspaceLimitsIn, admin: AdminDep, uow: UowDep
) -> None:
    await service.set_workspace_limits(uow, admin.user_id, workspace_id, data)


@router.get("/settings", response_model=AppSettingsOut)
async def get_app_settings(uow: UowDep) -> AppSettingsOut:
    return await service.read_settings(uow)


@router.put("/settings", status_code=204)
async def put_app_settings(data: AppSettingsIn, admin: AdminDep, uow: UowDep) -> None:
    await service.write_settings(uow, admin.user_id, data)
