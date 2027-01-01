from fastapi import APIRouter, Request

from app.core import ratelimit
from app.core.config import get_settings
from app.core.security import CurrentUserDep
from app.core.uow import UowDep
from app.modules.auth import service
from app.modules.auth.schemas import AuthOut, GateOut, TelegramAuthIn
from app.modules.billing import access
from app.modules.workspaces import service as workspaces_service
from app.modules.workspaces.schemas import InviteOut, SignInOut

router = APIRouter(tags=["auth"])


@router.post("/auth/telegram", response_model=AuthOut)
async def auth_telegram(
    body: TelegramAuthIn,
    request: Request,
    uow: UowDep,
) -> AuthOut:
    settings = get_settings()
    ip = request.client.host if request.client is not None else "unknown"
    await ratelimit.hit(f"rl:auth:{ip}", settings.rate_limit_auth_per_min)
    return await service.telegram_sign_in(uow, body.init_data)


@router.get("/me", response_model=SignInOut)
async def get_me(
    current_user: CurrentUserDep,
    uow: UowDep,
) -> SignInOut:
    return await workspaces_service.get_me(uow, current_user.user_id)


@router.get("/me/invite", response_model=InviteOut)
async def get_me_invite(
    current_user: CurrentUserDep,
    uow: UowDep,
) -> InviteOut:
    return await workspaces_service.get_invite(uow, current_user.user_id)


@router.get("/me/gate", response_model=GateOut)
async def get_me_gate(
    current_user: CurrentUserDep,
    uow: UowDep,
    refresh: bool = False,
) -> GateOut:
    settings = get_settings()
    # "member" means "may use the app": paid plans pass without joining the channel.
    member = await access.passes_gate(uow, current_user.telegram_id, refresh=refresh)
    return GateOut(member=member, channel_url=settings.channel_url)
