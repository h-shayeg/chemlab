from app.core.config import get_settings
from app.core.security import create_access_token
from app.core.uow import UnitOfWork
from app.modules.auth.schemas import AuthOut
from app.modules.auth.telegram import user_from_fields, validate_init_data
from app.modules.workspaces import service as workspaces_service
from app.modules.workspaces.referral import parse_ref_code


async def telegram_sign_in(uow: UnitOfWork, init_data: str) -> AuthOut:
    settings = get_settings()
    fields = validate_init_data(
        init_data,
        settings.bot_tokens,
        settings.auth_max_age_seconds,
    )
    tg_user = user_from_fields(fields)
    # start_param is part of the signed initData, so the Mini App sends nothing extra.
    ref_code = parse_ref_code(fields.get("start_param"))
    signed_in = await workspaces_service.sign_in(uow, tg_user, ref_code)
    token, expires_in = create_access_token(
        user_id=signed_in.user.id,
        telegram_id=tg_user.telegram_id,
    )
    return AuthOut(
        access_token=token,
        expires_in=expires_in,
        user=signed_in.user,
        workspaces=signed_in.workspaces,
    )
