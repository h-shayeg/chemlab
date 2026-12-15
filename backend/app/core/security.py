import time
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core import ratelimit
from app.core.config import get_settings
from app.core.errors import Unauthorized
from app.core.logging import get_logger

JWT_LEEWAY_SECONDS = 30

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentUser:
    user_id: UUID
    telegram_id: int


def create_access_token(
    user_id: UUID,
    telegram_id: int,
    now: int | None = None,
) -> tuple[str, int]:
    settings = get_settings()
    iat = int(time.time()) if now is None else now
    expires_in = settings.jwt_ttl_minutes * 60
    token = jwt.encode(
        {
            "sub": str(user_id),
            "tg": telegram_id,
            "iat": iat,
            "exp": iat + expires_in,
        },
        settings.jwt_secret,
        algorithm="HS256",
    )
    return token, expires_in


def decode_access_token(token: str) -> CurrentUser:
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=["HS256"],
            leeway=JWT_LEEWAY_SECONDS,
            options={"require": ["exp", "iat", "sub"]},
        )
    except jwt.PyJWTError as exc:
        get_logger().warning("jwt_rejected", reason=type(exc).__name__)
        raise Unauthorized("Invalid token") from exc

    sub = payload.get("sub")
    tg = payload.get("tg")
    if not isinstance(sub, str) or isinstance(tg, bool) or not isinstance(tg, int):
        get_logger().warning("jwt_rejected", reason="bad_claims")
        raise Unauthorized("Invalid token")

    try:
        user_id = UUID(sub)
    except ValueError as exc:
        get_logger().warning("jwt_rejected", reason="bad_claims")
        raise Unauthorized("Invalid token") from exc

    return CurrentUser(user_id=user_id, telegram_id=tg)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> CurrentUser:
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise Unauthorized("Missing token")

    user = decode_access_token(credentials.credentials)
    settings = get_settings()
    await ratelimit.hit(f"rl:user:{user.user_id}", settings.rate_limit_user_per_min)
    return user


CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]
