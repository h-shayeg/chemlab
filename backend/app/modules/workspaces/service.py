from uuid import UUID

from app.core.context import Role, WorkspaceCtx
from app.core.errors import Forbidden, NotFound, Unauthorized
from app.core.uow import UnitOfWork
from app.modules.workspaces import repository
from app.modules.workspaces.schemas import SignInOut, TelegramUserIn, UserOut, WorkspaceOut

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


async def load_ctx(uow: UnitOfWork, workspace_id: UUID, user_id: UUID) -> WorkspaceCtx:
    role = await repository.get_role(uow.session, workspace_id, user_id)
    if role is None:
        raise NotFound("Workspace not found")
    return WorkspaceCtx(workspace_id=workspace_id, user_id=user_id, role=role)


async def list_workspaces(uow: UnitOfWork, user_id: UUID) -> list[WorkspaceOut]:
    rows = await repository.list_for_user(uow.session, user_id)
    return [WorkspaceOut(id=ws.id, name=ws.name, kind=ws.kind, role=role) for ws, role in rows]
