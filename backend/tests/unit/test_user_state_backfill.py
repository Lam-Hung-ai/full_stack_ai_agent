"""The backfill moves the owner's pin/archive/folder into conversation_user_state.

It is its own dbmate migration file. The database before it is built the way
`tests/integration/test_migrations.py` builds one (dbmate, every migration but
that file); legacy chats are inserted by SQL into the old columns, the file's
`migrate:up` is run twice, and the result is read back through the
conversations repository and with plain SQL.
"""

import asyncio
import os
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

import psycopg
import pytest
from psycopg import sql
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.modules.conversations.repository import ConversationRepository

REPO_ROOT = Path(__file__).resolve().parents[3]
MIGRATIONS_DIR = REPO_ROOT / "db/migrations"
BACKFILL_FILES = sorted(MIGRATIONS_DIR.glob("*_backfill_conversation_user_state.sql"))
DATABASE = "user_state_backfill_check"
PINNED = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)
ARCHIVED = datetime(2026, 12, 2, 9, 0, tzinfo=UTC)


def _up_section(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    up = text.split("-- migrate:up", 1)[1]
    return up.split("-- migrate:down", 1)[0]


@pytest.fixture
def legacy(pg, tmp_path):
    """A migrated database that has everything except the backfill file."""
    dbmate = shutil.which("dbmate")
    assert dbmate, "dbmate is not on PATH; it is the project's migration runner"
    assert len(BACKFILL_FILES) == 1
    before = tmp_path / "migrations"
    before.mkdir()
    for path in MIGRATIONS_DIR.glob("*.sql"):
        if path != BACKFILL_FILES[0]:
            shutil.copy(path, before / path.name)

    pg.execute(f"DROP DATABASE IF EXISTS {DATABASE}")
    pg.execute(f"CREATE DATABASE {DATABASE}")
    target = make_url(os.environ["DATABASE_URL"]).set(database=DATABASE)
    libpq = target.set(drivername="postgresql").render_as_string(hide_password=False)
    result = subprocess.run(
        [
            dbmate,
            "--url",
            libpq + "?sslmode=disable",
            "--migrations-dir",
            str(before),
            "--no-dump-schema",
            "up",
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    with psycopg.connect(libpq, autocommit=True) as connection:
        yield connection, target
    pg.execute(f"DROP DATABASE IF EXISTS {DATABASE} WITH (FORCE)")


def _insert_user(connection, name: str) -> UUID:
    return connection.execute(
        "INSERT INTO chat_app.users(name, email) VALUES (%s, %s) RETURNING id",
        (name, f"{name}@example.test"),
    ).fetchone()[0]


def _workspace(connection, *, org: UUID | None, user: UUID) -> UUID:
    if org is None:
        statement = "SELECT id FROM chat_app.workspaces WHERE personal_user_id = %s"
        return connection.execute(statement, (user,)).fetchone()[0]
    return connection.execute(
        "SELECT id FROM chat_app.workspaces WHERE organization_id = %s", (org,)
    ).fetchone()[0]


def _chat(connection, workspace: UUID, owner: UUID, **legacy) -> UUID:
    chat = connection.execute(
        "INSERT INTO chat_app.conversations(workspace_id, owner_user_id) "
        "VALUES (%s, %s) RETURNING id",
        (workspace, owner),
    ).fetchone()[0]
    for column, value in legacy.items():
        connection.execute(
            sql.SQL("UPDATE chat_app.conversations SET {} = %s WHERE id = %s").format(
                sql.Identifier(column)
            ),
            (value, chat),
        )
    return chat


def _folder(connection, workspace: UUID, owner: UUID) -> UUID:
    return connection.execute(
        "INSERT INTO chat_app.conversation_folders(workspace_id, owner_user_id, name) "
        "VALUES (%s, %s, 'Dự án') RETURNING id",
        (workspace, owner),
    ).fetchone()[0]


def _states(connection) -> list[tuple]:
    return connection.execute(
        "SELECT conversation_id, user_id, organization_id, pinned_at, archived_at, "
        "folder_id FROM chat_app.conversation_user_state ORDER BY 1, 2"
    ).fetchall()


async def _read(target, *, workspace: UUID, owner: UUID, archived: bool):
    engine = create_async_engine(target.render_as_string(hide_password=False))
    try:
        async with AsyncSession(engine) as session:
            repository = ConversationRepository(session)
            rows, _ = await repository.list_for_owner(
                workspace_id=workspace,
                owner_user_id=owner,
                archived=archived,
                folder_id=None,
                unfiled=False,
                limit=50,
                offset=0,
            )
            return {row["id"]: row for row in rows}
    finally:
        await engine.dispose()


def test_backfill_keeps_owner_state_and_is_idempotent(legacy):
    connection, target = legacy
    owner = _insert_user(connection, "owner")
    org = connection.execute(
        "INSERT INTO chat_app.organizations(name, created_by) VALUES ('Org', %s) "
        "RETURNING id",
        (owner,),
    ).fetchone()[0]
    personal = _workspace(connection, org=None, user=owner)
    team = _workspace(connection, org=org, user=owner)

    folder = _folder(connection, personal, owner)
    pinned = _chat(connection, personal, owner, pinned_at=PINNED)
    archived = _chat(connection, personal, owner, archived_at=ARCHIVED)
    filed = _chat(connection, personal, owner, folder_id=folder)
    plain = _chat(connection, personal, owner)
    team_pinned = _chat(connection, team, owner, pinned_at=PINNED)

    backfill = _up_section(BACKFILL_FILES[0])
    connection.execute(backfill)
    first = _states(connection)
    connection.execute(backfill)
    assert _states(connection) == first

    by_chat = {row[0]: row for row in first}
    assert set(by_chat) == {pinned, archived, filed, team_pinned}
    assert plain not in by_chat
    assert by_chat[pinned][1:] == (owner, None, PINNED, None, None)
    assert by_chat[archived][1:] == (owner, None, None, ARCHIVED, None)
    assert by_chat[filed][1:] == (owner, None, None, None, folder)
    assert by_chat[team_pinned][1:] == (owner, org, PINNED, None, None)

    live = asyncio.run(_read(target, workspace=personal, owner=owner, archived=False))
    assert set(live) == {pinned, filed, plain}
    assert live[pinned]["pinned_at"] == PINNED
    assert live[filed]["folder_id"] == folder
    assert live[plain]["pinned_at"] is None
    assert live[plain]["archived_at"] is None
    assert live[plain]["folder_id"] is None
    gone = asyncio.run(_read(target, workspace=personal, owner=owner, archived=True))
    assert set(gone) == {archived}
    assert gone[archived]["archived_at"] == ARCHIVED


def test_backfill_skips_chats_whose_owner_left_the_organization(legacy):
    connection, _ = legacy
    owner = _insert_user(connection, "founder")
    leaver = _insert_user(connection, "leaver")
    org = connection.execute(
        "INSERT INTO chat_app.organizations(name, created_by) VALUES ('Org', %s) "
        "RETURNING id",
        (owner,),
    ).fetchone()[0]
    connection.execute(
        "INSERT INTO chat_app.organization_members(organization_id, user_id) "
        "VALUES (%s, %s)",
        (org, leaver),
    )
    team = _workspace(connection, org=org, user=owner)
    kept = _chat(connection, team, owner, pinned_at=PINNED)
    left = _chat(connection, team, leaver, pinned_at=PINNED)
    connection.execute(
        "UPDATE chat_app.organization_members SET is_active = false "
        "WHERE organization_id = %s AND user_id = %s",
        (org, leaver),
    )

    connection.execute(_up_section(BACKFILL_FILES[0]))

    assert [row[0] for row in _states(connection)] == [kept]
    assert left not in [row[0] for row in _states(connection)]


def test_backfill_keeps_state_of_a_locked_account_with_active_membership(legacy):
    connection, _ = legacy
    owner = _insert_user(connection, "founder")
    locked = _insert_user(connection, "locked")
    org = connection.execute(
        "INSERT INTO chat_app.organizations(name, created_by) VALUES ('Org', %s) "
        "RETURNING id",
        (owner,),
    ).fetchone()[0]
    connection.execute(
        "INSERT INTO chat_app.organization_members(organization_id, user_id) "
        "VALUES (%s, %s)",
        (org, locked),
    )
    team = _workspace(connection, org=org, user=owner)
    folder = _folder(connection, team, locked)
    chat = _chat(connection, team, locked, pinned_at=PINNED, folder_id=folder)
    connection.execute(
        "UPDATE chat_app.users SET is_active = false WHERE id = %s", (locked,)
    )

    backfill = _up_section(BACKFILL_FILES[0])
    connection.execute(backfill)
    connection.execute(backfill)
    connection.execute(
        "UPDATE chat_app.users SET is_active = true WHERE id = %s", (locked,)
    )

    assert _states(connection) == [(chat, locked, org, PINNED, None, folder)]
