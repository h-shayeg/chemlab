"""The channel gate, including the plans that do not need it."""

from app.core import gate
from app.core.uow import UnitOfWork
from app.modules.billing import entitlements
from app.modules.workspaces import service as workspaces_service


async def is_gate_exempt(uow: UnitOfWork, telegram_id: int) -> bool:
    """True when any workspace of this person has a plan without the channel gate.

    Decided per person, not per workspace, so the Mini App's one gate screen and
    the API always agree.
    """
    for workspace_id in await workspaces_service.list_workspace_ids(uow, telegram_id):
        ent = await entitlements.load(uow, workspace_id)
        if not ent.get_bool(entitlements.CHANNEL_GATE_REQUIRED, default=True):
            return True
    return False


async def passes_gate(uow: UnitOfWork, telegram_id: int, refresh: bool = False) -> bool:
    if await gate.is_member(telegram_id, refresh=refresh):
        return True
    return await is_gate_exempt(uow, telegram_id)
