from collections.abc import AsyncIterator, Callable
from functools import lru_cache
from typing import Annotated

import psycopg
from fastapi import Depends
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from app.config.settings import get_settings

#: Application tables live in `chat_app`. Trigger and helper functions in the
#: baseline reference them unqualified, so every connection needs this path.
SEARCH_PATH = "chat_app,public"
#: A server that accepts no connection must not hold the request; with several
#: addresses in the URL, the limit is for each.
CONNECT_SECONDS = 5


@lru_cache(maxsize=1)
def get_engine() -> AsyncEngine:
    """One engine per process, built on first use: importing this module reads
    no settings and opens nothing. `main.py` and the CLIs dispose it."""
    settings = get_settings()
    return create_async_engine(
        settings.database_url.get_secret_value(),
        pool_pre_ping=True,
        hide_parameters=True,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout=settings.db_pool_timeout,
        connect_args={
            "connect_timeout": CONNECT_SECONDS,
            "options": f"-csearch_path={SEARCH_PATH} "
            f"-cstatement_timeout={settings.db_statement_timeout_seconds}s",
        },
    )


async def ping() -> None:
    """Open a connection and close it: the server answered and let us in.

    Not a query through the pool. When the server hangs, a query on a
    connection that is already open cannot even be given up: psycopg asks the
    server to cancel it and waits. An attempt to connect just ends."""
    url = make_url(get_settings().database_url.get_secret_value())
    connection = await psycopg.AsyncConnection.connect(
        url.set(drivername="postgresql").render_as_string(hide_password=False),
        connect_timeout=CONNECT_SECONDS,
    )
    await connection.close()


async def dispose_engine() -> None:
    """Close the pool at shutdown; nothing to do when no engine was built."""
    if get_engine.cache_info().currsize:
        await get_engine().dispose()
        get_engine.cache_clear()


#: Opens a session of its own, for work outliving the request (a turn's task).
type SessionFactory = Callable[[], AsyncSession]


def open_session() -> AsyncSession:
    return AsyncSession(get_engine(), expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    """Provide one session per request; services commit their own writes."""
    async with open_session() as session:
        yield session


SessionDep = Annotated[AsyncSession, Depends(get_session)]
