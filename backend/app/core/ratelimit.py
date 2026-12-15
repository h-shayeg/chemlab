import asyncio

from redis.exceptions import RedisError

from app.core.errors import TooManyRequests
from app.core.logging import get_logger
from app.core.redis import get_redis


async def hit(key: str, limit: int, window_seconds: int = 60) -> None:
    try:
        async with asyncio.timeout(0.5):
            client = get_redis()
            count = int(await client.incr(key))
            if count == 1:
                await client.expire(key, window_seconds)
    except (RedisError, OSError, TimeoutError):
        get_logger().warning("ratelimit_unavailable")
        return

    if count > limit:
        raise TooManyRequests()
