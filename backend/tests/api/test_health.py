"""`/health` says the process is alive, `/health/ready` whether it can serve."""

import asyncio
import os
import signal
import socket
import time

import fakeredis
import pytest
from pydantic import SecretStr

from app.config.settings import get_settings
from app.infrastructure.http import health


async def ready(client):
    # Without its own limit the endpoint would hang here for ever.
    async with asyncio.timeout(5):
        return await client.get("/health/ready")


@pytest.fixture
def lose_database(client, monkeypatch):
    """Refused: nothing listens there. Silent: it accepts and never answers."""
    sockets = []

    def lose(how):
        server = socket.create_server(("127.0.0.1", 0))
        port = server.getsockname()[1]
        if how == "refused":
            server.close()
        else:
            sockets.append(server)
        url = f"postgresql+psycopg://x:secret@127.0.0.1:{port}/x"
        monkeypatch.setattr(get_settings(), "database_url", SecretStr(url))

    yield lose
    for server in sockets:
        server.close()


@pytest.fixture
def freeze_postgres(db):
    """Stop every process of the test server, except the one of this test, as
    when its machine or its disk hangs."""
    frozen = []

    def freeze():
        (server,) = db(
            "SELECT split_part(pg_read_file('postmaster.pid'), chr(10), 1)::int AS pid"
        )
        others = db("SELECT pid FROM pg_stat_activity WHERE pid <> pg_backend_pid()")
        for row in (server, *others):
            os.kill(row["pid"], signal.SIGSTOP)
            frozen.append(row["pid"])

    yield freeze
    for pid in frozen:
        os.kill(pid, signal.SIGCONT)


@pytest.fixture(autouse=True)
def short_wait(monkeypatch):
    monkeypatch.setattr(health, "CHECK_SECONDS", 0.5)


async def test_ready_when_everything_answers(client):
    response = await ready(client)
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok", "redis": "ok"}


@pytest.mark.parametrize("how", ["refused", "silent"])
async def test_not_ready_without_the_database_but_still_alive(
    client, lose_database, how
):
    lose_database(how)
    began = time.monotonic()
    response = await ready(client)
    assert time.monotonic() - began < 3
    # The states only: no address, no user, no error text.
    assert (response.status_code, response.json()) == (
        503,
        {"status": "unavailable", "database": "down", "redis": "ok"},
    )
    # Restarting the process would not bring the database back.
    assert (await client.get("/health")).json() == {"status": "ok"}


async def test_not_ready_while_the_database_hangs(
    client, make_user, login, freeze_postgres
):
    """The pool holds a connection that worked a moment ago: a query on it
    would wait for the server even after being cancelled."""
    await login(make_user("an@example.com"))
    assert (await ready(client)).json()["database"] == "ok"
    freeze_postgres()

    response = await ready(client)
    assert (response.status_code, response.json()["database"]) == (503, "down")


@pytest.mark.parametrize("how", ["refused", "silent"])
async def test_ready_but_degraded_without_redis(client, redis_server, monkeypatch, how):
    """The app goes on without it, so it must keep getting requests."""

    async def never(*_args, **_options):
        await asyncio.Event().wait()

    if how == "refused":
        redis_server.connected = False
    else:
        monkeypatch.setattr(fakeredis.FakeAsyncRedis, "execute_command", never)

    response = await ready(client)
    assert (response.status_code, response.json()) == (
        200,
        {"status": "degraded", "database": "ok", "redis": "down"},
    )


async def test_the_checks_run_side_by_side(client, lose_database, monkeypatch):
    async def never(*_args, **_options):
        await asyncio.Event().wait()

    lose_database("silent")
    monkeypatch.setattr(fakeredis.FakeAsyncRedis, "execute_command", never)
    began = time.monotonic()
    response = await ready(client)
    assert response.json()["status"] == "unavailable"
    assert time.monotonic() - began < 0.9
