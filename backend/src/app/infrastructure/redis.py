"""Shared Redis client, created in the app lifespan."""

from redis.asyncio import Redis

from app.config.settings import get_settings


def create_redis() -> Redis:
    """Tests replace this with an in-memory fake."""
    # A Redis that does not answer must not hold a turn or a request. Only
    # connecting is bounded here: a read timeout would also end the blocking
    # reads of the live view (XREAD, pub/sub), so each turn's writes carry
    # their own limit (`runner.LIVE_WRITE_SECONDS`).
    return Redis.from_url(get_settings().redis_url, socket_connect_timeout=5)
