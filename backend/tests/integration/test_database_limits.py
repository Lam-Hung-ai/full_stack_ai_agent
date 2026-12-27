"""A query that hangs, or a database that does not answer, gives its
connection back instead of holding a request for ever."""

import asyncio
import socket

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession

#: Well past the limits below: without them a test fails here, not hangs.
PATIENCE = 8


@pytest.fixture
async def engine(pg, monkeypatch):
    """An engine of its own, built from the settings as a test changes them."""
    from app.config.settings import get_settings
    from app.infrastructure.database import session

    built = []

    def build(**settings):
        for name, value in settings.items():
            monkeypatch.setattr(get_settings(), name, value)
        built.append(session.get_engine.__wrapped__())
        return built[-1]

    yield build
    for engine in built:
        await engine.dispose()


async def test_a_query_past_the_limit_is_cancelled(engine):
    async with AsyncSession(engine(db_statement_timeout_seconds=1)) as session:
        with pytest.raises(OperationalError, match="statement timeout"):
            async with asyncio.timeout(PATIENCE):
                await session.execute(text("SELECT pg_sleep(20)"))
        await session.rollback()
        # The connection itself is still good.
        assert (await session.execute(text("SELECT 1"))).scalar_one() == 1


async def test_waiting_for_a_lock_counts_too(engine, db, make_user):
    user = make_user("an@example.com")
    build = engine(db_statement_timeout_seconds=1)
    async with AsyncSession(build) as holder, AsyncSession(build) as waiter:
        lock = text("SELECT 1 FROM chat_app.users WHERE id = :id FOR UPDATE")
        await holder.execute(lock, {"id": user.id})
        with pytest.raises(OperationalError, match="statement timeout"):
            async with asyncio.timeout(PATIENCE):
                await waiter.execute(lock, {"id": user.id})


async def test_the_app_starts_with_a_limit(engine):
    async with AsyncSession(engine()) as session:
        limit = await session.execute(text("SHOW statement_timeout"))
        assert limit.scalar_one() == "30s"


async def test_a_server_that_never_answers_is_given_up(engine, monkeypatch):
    from pydantic import SecretStr

    from app.infrastructure.database import session as database

    monkeypatch.setattr(database, "CONNECT_SECONDS", 2)
    with socket.create_server(("127.0.0.1", 0)) as silent:
        url = f"postgresql+psycopg://x:x@127.0.0.1:{silent.getsockname()[1]}/x"
        async with AsyncSession(engine(database_url=SecretStr(url))) as session:
            with pytest.raises(OperationalError, match="timeout"):
                async with asyncio.timeout(PATIENCE):
                    await session.execute(text("SELECT 1"))
