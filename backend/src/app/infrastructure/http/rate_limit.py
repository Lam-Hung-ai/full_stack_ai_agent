"""Request limits per client IP (or per user), shared by every process
through Redis.

A brake against password guessing and mail flooding, not an exact quota: a
fixed window per client and endpoint group (S9). The client IP is
`request.client`, which uvicorn takes from `X-Forwarded-For` only for proxies
listed in `--forwarded-allow-ips` (van-hanh.md §3). When Redis cannot answer,
each process falls back to counting in its own memory rather than letting
every request through or refusing them all.
"""

import asyncio
import logging
from collections import OrderedDict, deque
from collections.abc import Awaitable, Callable
from time import monotonic, time

from fastapi import Request
from redis.exceptions import RedisError

from app.common.errors import fail
from app.infrastructure.http.authentication import CurrentUser

logger = logging.getLogger(__name__)

WINDOW_SECONDS = 60
MAX_TRACKED_CLIENTS = 10_000
#: A Redis that does not answer must not hold the request.
REDIS_SECONDS = 2

_buckets: OrderedDict[tuple[str, str], deque[float]] = OrderedDict()


def reset() -> None:
    """Clear every counter; tests only."""
    _buckets.clear()


def rate_limit(
    name: str, limit: int | Callable[[], int], *, window: int = WINDOW_SECONDS
) -> Callable[[Request], Awaitable[None]]:
    """Per client IP. The module owning the endpoints says how many; a limit
    from the settings is a function, read at each request."""

    async def dependency(request: Request) -> None:
        client = request.client.host if request.client else "unknown"
        allowed = limit() if callable(limit) else limit
        await _hit(request, name, client, allowed, window)

    return dependency


def user_rate_limit(
    name: str, limit: int, *, window: int
) -> Callable[[Request, CurrentUser], Awaitable[None]]:
    """Per signed-in user, wherever the requests come from."""

    async def dependency(request: Request, user: CurrentUser) -> None:
        await _hit(request, name, f"user:{user.id}", limit, window)

    return dependency


async def _hit(
    request: Request, name: str, client: str, allowed: int, window: int
) -> None:
    retry = {"Retry-After": str(window)}
    redis = getattr(request.app.state, "redis", None)
    if redis is not None:
        try:
            key = f"ratelimit:{name}:{client}:{int(time() // window)}"
            async with asyncio.timeout(REDIS_SECONDS):
                async with redis.pipeline(transaction=True) as pipe:
                    pipe.incr(key)
                    pipe.expire(key, window)
                    count, _ = await pipe.execute()
        except RedisError, TimeoutError:
            logger.warning("Rate limit falls back to memory: Redis unavailable")
        else:
            if count > allowed:
                fail(429, "rate_limited", headers=retry)
            return
    key = (name, client)
    timestamp = monotonic()
    bucket = _buckets.setdefault(key, deque())
    _buckets.move_to_end(key)
    while bucket and bucket[0] < timestamp - window:
        bucket.popleft()
    if len(bucket) >= allowed:
        fail(429, "rate_limited", headers=retry)
    bucket.append(timestamp)
    while len(_buckets) > MAX_TRACKED_CLIENTS:
        _buckets.popitem(last=False)
