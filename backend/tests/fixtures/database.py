"""Disposable PostgreSQL fixtures used by integration and API tests."""

import os
from typing import LiteralString

import psycopg
import pytest
from psycopg import sql

from tests.support.postgres import (
    apply_schema,
    setup_checkpoints,
    temporary_postgres,
)


@pytest.fixture(scope="session")
def pg():
    with temporary_postgres() as (url, connection):
        os.environ.update(
            DATABASE_URL=url.replace("postgresql://", "postgresql+psycopg://", 1),
            ALLOWED_ORIGINS='["http://localhost:3000"]',
            LOG_FORMAT="text",
            JWT_SECRET="test-only-signing-key-at-least-32-bytes-long",
            COOKIE_SECURE="false",
            REGISTRATION_ENABLED="true",
            AUTH_RATE_LIMIT="10000",
            # Letters go to the `mailbox` fixture or nowhere, never to SMTP.
            SMTP_HOST="",
            # No outside service of the dev machine's .env: tests that need
            # one fake it (web search, Gotenberg).
            SEARXNG_URL="",
            CRAWL4AI_URL="",
            CRAWL4AI_API_TOKEN="",
            TAVILY_API_KEY="",
            EXA_API_KEY="",
            GOTENBERG_URL="",
            # Tracing stays off: with the dev machine's keys the app would send
            # every test's traces to a real Langfuse and wait for it at shutdown.
            LANGFUSE_PUBLIC_KEY="",
            LANGFUSE_SECRET_KEY="",
        )
        # Settings are cached on first use and the engine is built on first
        # use: both must see the test database.
        from app.config.settings import get_settings
        from app.infrastructure.database.session import get_engine

        get_settings.cache_clear()
        assert get_engine.cache_info().currsize == 0, (
            "the engine was built before the `pg` fixture: it would point at the "
            ".env database instead of the test database"
        )
        apply_schema(connection)
        setup_checkpoints(url)
        yield connection


@pytest.fixture
def db(pg: psycopg.Connection):
    """Empty every application table, then return a small query helper."""
    # The permission catalog is reference data loaded once per session.
    # So is the saver's migration log; its checkpoints are per test.
    tables = pg.execute(
        "SELECT schemaname, tablename FROM pg_tables "
        "WHERE (schemaname = 'chat_app' AND tablename <> 'permissions') "
        "OR (schemaname = 'langgraph_checkpoints' "
        "AND tablename <> 'checkpoint_migrations')"
    ).fetchall()
    # Turns forbid TRUNCATE by trigger; replica mode skips triggers for
    # this statement only, on the test superuser's connection.
    pg.execute("SET session_replication_role = replica")
    pg.execute(
        sql.SQL("TRUNCATE {} CASCADE").format(
            sql.SQL(", ").join(sql.Identifier(schema, name) for schema, name in tables)
        )
    )
    pg.execute("RESET session_replication_role")

    def query(statement: LiteralString, params: tuple | dict = ()) -> list[dict]:
        with pg.cursor() as cursor:
            cursor.execute(statement, params)
            if cursor.description is None:
                return []
            names = [column.name for column in cursor.description]
            return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]

    return query
