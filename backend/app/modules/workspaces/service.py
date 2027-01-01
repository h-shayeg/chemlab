from uuid import UUID

from app.core.config import get_settings
from app.core.context import Role, WorkspaceCtx
from app.core.errors import Forbidden, NotConfigured, NotFound, Unauthorized
from app.core.logging import get_logger
from app.core.uow import UnitOfWork
from app.modules.workspaces import repository
from app.modules.workspaces.schemas import (
    InviteOut,
    SignInOut,
    TelegramUserIn,
    UserOut,
    WorkspaceOut,
)

PERSONAL_WORKSPACE_NAME = "آزمایشگاه من"


async def register_referred_user(uow: UnitOfWork, data: TelegramUserIn, ref_code: str) -> None:
    """Record who invited a bot user; the workspace is created at first Mini App sign-in."""
    await repository.upsert_user(uow.session, data, ref_code)


async def sign_in(
    uow: UnitOfWork,
    data: TelegramUserIn,
    ref_code: str | None = None,
) -> SignInOut:
    user = await repository.upsert_user(uow.session, data, ref_code)
    if user.is_blocked:
        raise Forbidden("User is blocked")

    ws = await repository.insert_personal_workspace(
        uow.session,
        user.id,
        PERSONAL_WORKSPACE_NAME,
    )
    if ws is not None:
        await repository.add_member(uow.session, ws.id, user.id, Role.owner)
    else:
        await repository.get_personal_workspace(uow.session, user.id)

    workspaces = await list_workspaces(uow, user.id)
    return SignInOut(
        user=UserOut.model_validate(user),
        workspaces=workspaces,
    )


async def personal_context(uow: UnitOfWork, data: TelegramUserIn) -> WorkspaceCtx:
    """The sender's own workspace, for requests that come through the bot."""
    signed_in = await sign_in(uow, data)
    personal = next(ws for ws in signed_in.workspaces if ws.kind == "personal")
    return WorkspaceCtx(workspace_id=personal.id, user_id=signed_in.user.id, role=personal.role)


async def get_me(uow: UnitOfWork, user_id: UUID) -> SignInOut:
    user = await repository.get_user(uow.session, user_id)
    if user is None:
        raise Unauthorized("User not found")
    if user.is_blocked:
        raise Forbidden("User is blocked")

    workspaces = await list_workspaces(uow, user.id)
    return SignInOut(
        user=UserOut.model_validate(user),
        workspaces=workspaces,
    )


async def get_invite(uow: UnitOfWork, user_id: UUID) -> InviteOut:
    user = await repository.get_user(uow.session, user_id)
    if user is None:
        raise Unauthorized("User not found")
    if user.is_blocked:
        raise Forbidden("User is blocked")

    # Built per request, so changing the bot changes every link.
    username = get_settings().bot_username
    if not username:
        get_logger().error("invite_link_not_configured", setting="TELEGRAM_BOT_USERNAME")
        raise NotConfigured("Invite links are not configured")
    return InviteOut(
        link=f"https://t.me/{username}?start=ref_{user.ref_code}",
        invited_count=await repository.count_referred(uow.session, user.id),
    )


async def load_ctx(uow: UnitOfWork, workspace_id: UUID, user_id: UUID) -> WorkspaceCtx:
    role = await repository.get_role(uow.session, workspace_id, user_id)
    if role is None:
        raise NotFound("Workspace not found")
    return WorkspaceCtx(workspace_id=workspace_id, user_id=user_id, role=role)


async def list_workspaces(uow: UnitOfWork, user_id: UUID) -> list[WorkspaceOut]:
    rows = await repository.list_for_user(uow.session, user_id)
    return [WorkspaceOut(id=ws.id, name=ws.name, kind=ws.kind, role=role) for ws, role in rows]


async def list_workspace_ids(uow: UnitOfWork, telegram_id: int) -> list[UUID]:
    return await repository.list_ids_for_telegram(uow.session, telegram_id)


async def lock_storage_used(uow: UnitOfWork, workspace_id: UUID) -> int:
    """Bytes in use, locking the workspace row until the transaction ends."""
    return await repository.lock_storage_used(uow.session, workspace_id)


async def add_storage_used(uow: UnitOfWork, workspace_id: UUID, size: int, quota: int) -> bool:
    return await repository.add_storage_used(uow.session, workspace_id, size, quota)


async def release_storage_used(uow: UnitOfWork, workspace_id: UUID, size: int) -> None:
    await repository.release_storage_used(uow.session, workspace_id, size)
