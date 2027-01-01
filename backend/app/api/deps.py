from typing import Annotated
from uuid import UUID

from fastapi import Depends

from app.core.config import get_settings
from app.core.context import WorkspaceCtx
from app.core.errors import GateRequired
from app.core.security import CurrentUserDep
from app.core.uow import UowDep
from app.modules.billing import access
from app.modules.workspaces import service as workspaces_service


async def get_workspace_ctx(
    ws: UUID,
    user: CurrentUserDep,
    uow: UowDep,
) -> WorkspaceCtx:
    return await workspaces_service.load_ctx(uow, ws, user.user_id)


WorkspaceCtxDep = Annotated[WorkspaceCtx, Depends(get_workspace_ctx)]


async def require_gate(user: CurrentUserDep, uow: UowDep) -> None:
    if not await access.passes_gate(uow, user.telegram_id):
        raise GateRequired(extra={"channel_url": get_settings().channel_url})


GateDep = Depends(require_gate)
