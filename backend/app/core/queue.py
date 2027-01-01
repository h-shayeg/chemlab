from functools import lru_cache

from arq.connections import ArqRedis

from app.core.config import get_settings


@lru_cache
def get_queue() -> ArqRedis:
    """ARQ client for adding jobs. Connects on first use."""
    # Short timeouts: the caller is usually answering a webhook.
    queue: ArqRedis = ArqRedis.from_url(
        get_settings().redis_url, socket_connect_timeout=2, socket_timeout=2
    )
    return queue


async def close_queue() -> None:
    if get_queue.cache_info().currsize:
        await get_queue().aclose()
        get_queue.cache_clear()
