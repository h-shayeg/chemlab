"""Best-effort Redis cache: when Redis is unreachable, callers read the database."""

from redis.exceptions import RedisError

from app.core.redis import get_redis

TTL_SECONDS = 60
_REDIS_ERRORS = (RedisError, OSError, TimeoutError)


async def read(key: str) -> str | None:
    try:
        cached: str | None = await get_redis().get(key)
    except _REDIS_ERRORS:
        return None
    return cached


async def write(key: str, value: str) -> None:
    try:
        await get_redis().set(key, value, ex=TTL_SECONDS)
    except _REDIS_ERRORS:
        return


async def drop(key: str) -> None:
    try:
        await get_redis().delete(key)
    except _REDIS_ERRORS:
        return
