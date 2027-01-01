from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.core.config import get_settings
from app.core.context import Role, WorkspaceCtx
from app.core.errors import Conflict, Forbidden, NotConfigured, NotFound, Unauthorized
from app.core.logging import get_logger
from app.core.pagination import Page, decode_cursor, encode_cursor
from app.core.uow import UnitOfWork
from app.modules.workspaces import repository, team_repository
from app.modules.workspaces.models import User
from app.modules.workspaces.schemas import (
    InviteOut,
    SignInOut,
    TelegramUserIn,
    UserOut,
    UserSummary,
    UserTotals,
    UserWorkspace,
    WorkspaceOut,
)

PERSONAL_WORKSPACE_NAME = "آزمایشگاه من"


def _is_admin(user: User) -> bool:
    return user.is_platform_admin or user.telegram_id in get_settings().admin_ids


def _user_out(user: User) -> UserOut:
    return UserOut.model_validate(user).model_copy(update={"is_platform_admin": _is_admin(user)})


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
        user=_user_out(user),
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
        user=_user_out(user),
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
    access = await repository.get_access(uow.session, workspace_id, user_id)
    if access is None:
        raise NotFound("Workspace not found")
    role, blocked = access
    # Here and not only at sign-in, so that blocking someone also stops an open session.
    if blocked:
        raise Forbidden("User is blocked")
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


# Platform administration. Callers check `require_platform_admin` first.

ACTIVE_WINDOW = timedelta(days=7)
_EASTERN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


async def require_platform_admin(uow: UnitOfWork, user_id: UUID) -> None:
    user = await repository.get_user(uow.session, user_id)
    if user is None:
        raise Unauthorized("User not found")
    if user.is_blocked or not _is_admin(user):
        raise Forbidden("Platform admin only")


def _summary(user: User) -> UserSummary:
    return UserSummary.model_validate(user).model_copy(
        update={"is_platform_admin": _is_admin(user)}
    )


async def search_users(
    uow: UnitOfWork, query: str, limit: int, cursor: str | None
) -> Page[UserSummary]:
    """Newest first. `query` matches a name or username, or a whole Telegram id."""
    text = query.strip().removeprefix("@")
    digits = text.translate(_EASTERN_DIGITS)
    telegram_id = int(digits) if digits.isdecimal() and len(digits) <= 18 else None
    after = decode_cursor(cursor) if cursor is not None else None
    users = await repository.search_users(uow.session, text, telegram_id, limit + 1, after)
    next_cursor = None
    if len(users) > limit:
        users = users[:limit]
        next_cursor = encode_cursor(users[-1].created_at, users[-1].id)
    return Page[UserSummary](items=[_summary(user) for user in users], next_cursor=next_cursor)


async def _existing_user(uow: UnitOfWork, user_id: UUID) -> User:
    user = await repository.get_user(uow.session, user_id)
    if user is None:
        raise NotFound("User not found")
    return user


async def get_user_summary(uow: UnitOfWork, user_id: UUID) -> UserSummary:
    return _summary(await _existing_user(uow, user_id))


async def count_invited(uow: UnitOfWork, user_id: UUID) -> int:
    return await repository.count_referred(uow.session, user_id)


async def list_user_workspaces(uow: UnitOfWork, user_id: UUID) -> list[UserWorkspace]:
    rows = await repository.list_for_user(uow.session, user_id)
    counts = await repository.member_counts(uow.session, [ws.id for ws, _ in rows])
    return [
        UserWorkspace(
            id=ws.id,
            name=ws.name,
            kind=ws.kind,
            role=role,
            storage_used_bytes=ws.storage_used_bytes,
            member_count=counts.get(ws.id, 0),
        )
        for ws, role in rows
    ]


async def set_blocked(uow: UnitOfWork, actor_id: UUID, user_id: UUID, blocked: bool) -> None:
    user = await _existing_user(uow, user_id)
    if blocked:
        if user.id == actor_id or _is_admin(user):
            raise Conflict("An admin cannot be blocked")
        # Their unused team links must not keep working.
        await team_repository.delete_all_pending_invites_by(uow.session, user.id)
    user.is_blocked = blocked
    await uow.session.flush()


async def get_workspace_kind(uow: UnitOfWork, workspace_id: UUID) -> str:
    kind = await repository.get_kind(uow.session, workspace_id)
    if kind is None:
        raise NotFound("Workspace not found")
    return kind


async def user_totals(uow: UnitOfWork) -> UserTotals:
    return await repository.user_totals(uow.session, datetime.now(UTC) - ACTIVE_WINDOW)
