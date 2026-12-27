"""Shared Redis connection."""

from functools import lru_cache

from redis import Redis, RedisError
from redis.backoff import NoBackoff
from redis.retry import Retry

from app.core.config import get_settings


@lru_cache
def get_redis() -> Redis:
    """Return the shared client.

    Short timeouts keep requests fast when Redis is down. The single retry
    replaces a pooled connection that was lost when Redis restarted.
    """
    return Redis.from_url(
        get_settings().REDIS_URL,
        socket_connect_timeout=0.5,
        socket_timeout=0.5,
        retry=Retry(NoBackoff(), 1),
    )


def is_available() -> bool:
    """Tell within about a second if Redis answers."""
    try:
        return bool(get_redis().ping())
    except RedisError:
        return False
