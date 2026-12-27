"""Whether the process is alive, and whether it can serve requests.

Two endpoints, because the answers lead to different actions: a process that is
not alive is restarted, one that is not ready only gets no new requests.
Restarting while the database is away would cut the turns still being answered
and bring nothing back. Both are for the proxy or the orchestrator, outside
`/api/v1`; they say which dependency is down, never where it is or why.
"""

import asyncio
import logging
from collections.abc import Awaitable
from typing import Literal

import psycopg
from fastapi import APIRouter, Request, Response, status
from pydantic import BaseModel
from redis.exceptions import RedisError

from app.infrastructure.database.session import ping

logger = logging.getLogger(__name__)

#: A dependency that takes longer counts as down.
CHECK_SECONDS = 2.0

type State = Literal["ok", "down"]

router = APIRouter(prefix="/health", tags=["Health"])


class Readiness(BaseModel):
    status: Literal["ok", "degraded", "unavailable"]
    database: State
    redis: State


@router.get("")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get(
    "/ready",
    response_model=Readiness,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": Readiness}},
)
async def ready(request: Request, response: Response) -> Readiness:
    """503 without PostgreSQL: nothing works. Without Redis the app goes on
    with less (running turns are not shown live, limits are counted per
    process), so it stays ready: 200, `degraded`."""
    database, redis = await asyncio.gather(
        _state("database", ping()), _state("redis", request.app.state.redis.ping())
    )
    if database == "down":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return Readiness(status="unavailable", database=database, redis=redis)
    overall = "ok" if redis == "ok" else "degraded"
    return Readiness(status=overall, database=database, redis=redis)


async def _state(name: str, check: Awaitable[object]) -> State:
    try:
        async with asyncio.timeout(CHECK_SECONDS):
            await check
    except psycopg.Error, RedisError, OSError:  # TimeoutError is an OSError
        logger.warning(
            "health.dependency_down", extra={"fields": {"name": name}}, exc_info=True
        )
        return "down"
    return "ok"
