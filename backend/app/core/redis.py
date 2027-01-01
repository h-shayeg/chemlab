import asyncio
from functools import lru_cache

from redis.asyncio import Redis

from app.core.config import get_settings


@lru_cache
def get_redis() -> Redis:
    client: Redis = Redis.from_url(get_settings().redis_url, decode_responses=True)
    return client


async def check_redis() -> bool:
    try:
        async with asyncio.timeout(2):
            return bool(await get_redis().ping())
    except Exception:
        return False
