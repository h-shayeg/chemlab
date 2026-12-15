import asyncio

from fastapi import Depends
from redis.exceptions import RedisError

from app.core.config import get_settings
from app.core.errors import GateRequired
from app.core.logging import get_logger
from app.core.redis import get_redis
from app.core.security import CurrentUserDep
from app.core.telegram import get_telegram, parse_chat_id

_MEMBER_TTL = 900
_NON_MEMBER_TTL = 60
_FAIL_OPEN_TTL = 60
_REFRESH_THROTTLE_TTL = 30
_TELEGRAM_TIMEOUT = 3.0
_REDIS_ERRORS = (RedisError, OSError, TimeoutError)


def _member_key(telegram_id: int) -> str:
    return f"gate:{telegram_id}"


def _refresh_key(telegram_id: int) -> str:
    return f"gate:refresh:{telegram_id}"


async def _cache_write(telegram_id: int, value: str, ex: int) -> None:
    try:
        await get_redis().set(_member_key(telegram_id), value, ex=ex)
    except _REDIS_ERRORS:
        return


async def set_member(telegram_id: int, member: bool) -> None:
    value = "1" if member else "0"
    ttl = _MEMBER_TTL if member else _NON_MEMBER_TTL
    await _cache_write(telegram_id, value, ttl)


async def is_member(telegram_id: int, refresh: bool = False) -> bool:
    settings = get_settings()
    channel_raw = settings.required_channel_id.strip()
    if not channel_raw:
        return True

    bypass_cache = False
    if refresh:
        try:
            bypass_cache = bool(
                await get_redis().set(
                    _refresh_key(telegram_id),
                    "1",
                    ex=_REFRESH_THROTTLE_TTL,
                    nx=True,
                )
            )
        except _REDIS_ERRORS:
            bypass_cache = False

    if not bypass_cache:
        try:
            cached = await get_redis().get(_member_key(telegram_id))
        except _REDIS_ERRORS:
            cached = None
        if cached == "1":
            return True
        if cached == "0":
            return False

    chat_id = parse_chat_id(channel_raw)
    try:
        async with asyncio.timeout(_TELEGRAM_TIMEOUT):
            member = await get_telegram().is_chat_member(chat_id, telegram_id)
    except Exception as exc:
        get_logger().warning("gate_check_failed", exc_info=exc)
        await _cache_write(telegram_id, "1", _FAIL_OPEN_TTL)
        return True

    await set_member(telegram_id, member)
    return member


async def require_gate(user: CurrentUserDep) -> None:
    if not await is_member(user.telegram_id):
        raise GateRequired(extra={"channel_url": get_settings().channel_url})


GateDep = Depends(require_gate)
