"""Schema of shared live conversations: participants, per-user state, triggers.

Everything runs in SQL on the disposable test database; no route or service
reads these tables yet.
"""

import itertools
import json
import threading
import time
import uuid
from collections.abc import Callable
from typing import Any, LiteralString

import psycopg
import pytest

Query = Callable[..., list[dict]]
_counter = itertools.count(1)


def _user(db: Query, name: str) -> str:
    n = next(_counter)
    return db(
        "INSERT INTO chat_app.users(name, email) VALUES (%s, %s) RETURNING id",
        (name, f"{name}{n}@example.test"),
    )[0]["id"]


def _org(db: Query, creator: str, *members: str) -> tuple[str, str]:
    org = db(
        "INSERT INTO chat_app.organizations(name, created_by) VALUES ('Org', %s) "
        "RETURNING id",
        (creator,),
    )[0]["id"]
    for member in members:
        db(
            "INSERT INTO chat_app.organization_members(organization_id, user_id) "
            "VALUES (%s, %s)",
            (org, member),
        )
    workspace = db(
        "SELECT id FROM chat_app.workspaces WHERE organization_id = %s", (org,)
    )
    return org, workspace[0]["id"]


def _conversation(db: Query, workspace: str, owner: str) -> str:
    return db(
        "INSERT INTO chat_app.conversations(workspace_id, owner_user_id) "
        "VALUES (%s, %s) RETURNING id",
        (workspace, owner),
    )[0]["id"]


def _participant(db: Query, conversation: str, user: str, org: str) -> None:
    db(
        "INSERT INTO chat_app.conversation_participants"
        "(conversation_id, user_id, organization_id) VALUES (%s, %s, %s)",
        (conversation, user, org),
    )


def _file(
    db: Query, uploader: str, workspace: str | None = None, key: str | None = None
) -> str:
    """A private file; `workspace` gives it the backend-issued final key."""
    file_id = str(uuid.uuid4())
    if key is None:
        key = (
            f"private/workspaces/{workspace}/files/{file_id}"
            if workspace
            else f"private/f/{file_id}"
        )
    return db(
        "INSERT INTO chat_app.stored_files(id, bucket, object_key, original_name, "
        "content_type, visibility, size_bytes, uploaded_by) "
        "VALUES (%s, 'bucket-a', %s, 'a.txt', 'text/plain', 'private', 1, %s) "
        "RETURNING id",
        (file_id, key, uploader),
    )[0]["id"]


def _link(pg: psycopg.Connection, conversation: str, file: str) -> None:
    """Create a completed user turn that carries the file, in one transaction."""
    content: Any = json.dumps([{"id": "m1", "role": "user", "content": "hi"}])
    with pg.transaction():
        turn = pg.execute(
            "INSERT INTO chat_app.turns(conversation_id, role, status, content) "
            "VALUES (%s, 'user', 'pending', %s::jsonb) RETURNING id",
            (conversation, content),
        ).fetchone()
        assert turn is not None
        pg.execute(
            "INSERT INTO chat_app.turn_files(turn_id, stored_file_id) VALUES (%s, %s)",
            (turn[0], file),
        )
        pg.execute(
            "UPDATE chat_app.turns SET status = 'completed' WHERE id = %s", (turn[0],)
        )


_COUNTS: dict[str, LiteralString] = {
    "conversation_participants": (
        "SELECT count(*) AS n FROM chat_app.conversation_participants "
        "WHERE conversation_id = %s"
    ),
    "conversation_user_state": (
        "SELECT count(*) AS n FROM chat_app.conversation_user_state "
        "WHERE conversation_id = %s"
    ),
}


def _links(db: Query, file: str) -> int:
    return db(
        "SELECT count(*) AS n FROM chat_app.turn_files WHERE stored_file_id = %s",
        (file,),
    )[0]["n"]


def _count(db: Query, table: str, conversation: str) -> int:
    return db(_COUNTS[table], (conversation,))[0]["n"]


@pytest.fixture
def world(db: Query):
    owner, guest, third = (_user(db, n) for n in ("owner", "guest", "third"))
    org, workspace = _org(db, owner, guest, third)
    conversation = _conversation(db, workspace, owner)
    return {
        "owner": owner,
        "guest": guest,
        "third": third,
        "org": org,
        "workspace": workspace,
        "conversation": conversation,
    }


def test_participant_file_links_to_shared_turn(pg, db, world):
    _participant(db, world["conversation"], world["guest"], world["org"])
    _link(pg, world["conversation"], _file(db, world["guest"], world["workspace"]))
    _link(pg, world["conversation"], _file(db, world["owner"]))


def test_stranger_and_foreign_chat_files_are_refused(pg, db, world):
    w = world
    _participant(db, w["conversation"], w["guest"], w["org"])
    # A member who was not invited cannot attach even a file with a valid final
    # key of this workspace; nothing is linked after the failure, and the same
    # file attaches once the member is invited.
    invited_later = _file(db, w["third"], w["workspace"])
    with pytest.raises(
        psycopg.errors.RaiseException, match="attributed to conversation"
    ):
        _link(pg, w["conversation"], invited_later)
    assert _links(db, invited_later) == 0
    _participant(db, w["conversation"], w["third"], w["org"])
    _link(pg, w["conversation"], invited_later)
    assert _links(db, invited_later) == 1
    db(
        "DELETE FROM chat_app.conversation_participants WHERE user_id = %s",
        (w["third"],),
    )
    # A participant file already used in this chat cannot move to another chat.
    other = _conversation(db, w["workspace"], w["owner"])
    _participant(db, other, w["guest"], w["org"])
    shared = _file(db, w["guest"], w["workspace"])
    _link(pg, w["conversation"], shared)
    with pytest.raises(psycopg.Error):
        _link(pg, other, shared)
    # A file of a chat in another organization stays refused.
    outsider = _user(db, "outsider")
    _, other_workspace = _org(db, outsider)
    foreign = _conversation(db, other_workspace, outsider)
    outsider_file = _file(db, outsider)
    _link(pg, foreign, outsider_file)
    with pytest.raises(psycopg.Error):
        _link(pg, w["conversation"], outsider_file)
    # Without a participant row the uploader is not the owner: refused.
    solo = _conversation(db, w["workspace"], w["owner"])
    with pytest.raises(psycopg.Error):
        _link(pg, solo, _file(db, w["guest"]))


def test_snapshot_with_participant_file_passes_guards(pg, db, world):
    w = world
    _participant(db, w["conversation"], w["guest"], w["org"])
    file = _file(db, w["guest"], w["workspace"])
    _link(pg, w["conversation"], file)
    share = db(
        "INSERT INTO chat_app.conversation_shares(source_conversation_id, "
        "workspace_id, created_by, mode, organization_id, link_token_hash) "
        "VALUES (%s, %s, %s, 'organization', %s, %s) RETURNING id",
        (w["conversation"], w["workspace"], w["owner"], w["org"], "a" * 64),
    )[0]["id"]
    snapshot = db(
        "INSERT INTO chat_app.share_snapshots(share_id, workspace_id, version, title) "
        "VALUES (%s, %s, 1, 't') RETURNING id",
        (share, w["workspace"]),
    )[0]["id"]
    db(
        "INSERT INTO chat_app.share_snapshot_files(snapshot_id, workspace_id, "
        "stored_file_id) VALUES (%s, %s, %s)",
        (snapshot, w["workspace"], file),
    )
    # Removing the participant afterwards does not break the existing mapping
    # and a file of someone never invited is still refused.
    db(
        "DELETE FROM chat_app.conversation_participants WHERE user_id = %s",
        (w["guest"],),
    )
    stranger_file = _file(db, w["third"])
    with pytest.raises(psycopg.Error):
        db(
            "INSERT INTO chat_app.share_snapshot_files(snapshot_id, workspace_id, "
            "stored_file_id) VALUES (%s, %s, %s)",
            (snapshot, w["workspace"], stranger_file),
        )


def test_participant_guard(db, world):
    w = world
    with pytest.raises(psycopg.Error):  # the owner is not a participant
        _participant(db, w["conversation"], w["owner"], w["org"])
    with pytest.raises(psycopg.Error):  # a personal workspace cannot be shared
        personal = db(
            "SELECT id FROM chat_app.workspaces WHERE personal_user_id = %s",
            (w["owner"],),
        )[0]["id"]
        _participant(db, _conversation(db, personal, w["owner"]), w["guest"], w["org"])
    outsider = _user(db, "outsider")
    with pytest.raises(psycopg.Error):  # not a member of the organization
        _participant(db, w["conversation"], outsider, w["org"])
    db(
        "UPDATE chat_app.organization_members SET is_active = false "
        "WHERE organization_id = %s AND user_id = %s",
        (w["org"], w["third"]),
    )
    with pytest.raises(psycopg.Error):  # inactive member
        _participant(db, w["conversation"], w["third"], w["org"])
    _participant(db, w["conversation"], w["guest"], w["org"])
    with pytest.raises(psycopg.Error):  # no duplicates
        _participant(db, w["conversation"], w["guest"], w["org"])


def test_user_state_guard_and_folder_cleanup(db, world):
    w = world
    _participant(db, w["conversation"], w["guest"], w["org"])
    folder = db(
        "INSERT INTO chat_app.conversation_folders(workspace_id, owner_user_id, name) "
        "VALUES (%s, %s, 'f') RETURNING id",
        (w["workspace"], w["guest"]),
    )[0]["id"]
    insert = (
        "INSERT INTO chat_app.conversation_user_state"
        "(conversation_id, user_id, organization_id, folder_id) VALUES (%s, %s, %s, %s)"
    )
    with pytest.raises(psycopg.Error):  # not owner or participant
        db(insert, (w["conversation"], w["third"], w["org"], None))
    with pytest.raises(psycopg.Error):  # folder of someone else
        db(insert, (w["conversation"], w["owner"], w["org"], folder))
    db(insert, (w["conversation"], w["guest"], w["org"], folder))
    db("DELETE FROM chat_app.conversation_folders WHERE id = %s", (folder,))
    state = db(
        "SELECT folder_id FROM chat_app.conversation_user_state WHERE user_id = %s",
        (w["guest"],),
    )
    assert state == [{"folder_id": None}]


def _state(db: Query, conversation: str, *users: str) -> None:
    for user in users:
        org = db(
            "SELECT w.organization_id AS o FROM chat_app.conversations c "
            "JOIN chat_app.workspaces w ON w.id = c.workspace_id WHERE c.id = %s",
            (conversation,),
        )[0]["o"]
        db(
            "INSERT INTO chat_app.conversation_user_state"
            "(conversation_id, user_id, organization_id, pinned_at) "
            "VALUES (%s, %s, %s, now())",
            (conversation, user, org),
        )


def test_deleting_chat_revokes_participants_and_state(db, world):
    w = world
    _participant(db, w["conversation"], w["guest"], w["org"])
    _state(db, w["conversation"], w["owner"], w["guest"])
    db(
        "UPDATE chat_app.conversations SET deleted_at = now() WHERE id = %s",
        (w["conversation"],),
    )
    assert _count(db, "conversation_participants", w["conversation"]) == 0
    assert _count(db, "conversation_user_state", w["conversation"]) == 0


@pytest.mark.parametrize("how", ["deactivate", "delete"])
def test_participant_leaving_revokes_only_their_rows(db, world, how):
    w = world
    _participant(db, w["conversation"], w["guest"], w["org"])
    _participant(db, w["conversation"], w["third"], w["org"])
    _state(db, w["conversation"], w["owner"], w["guest"], w["third"])
    where = "WHERE organization_id = %s AND user_id = %s"
    if how == "deactivate":
        db(
            "UPDATE chat_app.organization_members SET is_active = false, "
            f"left_at = now() {where}",
            (w["org"], w["guest"]),
        )
    else:
        db(f"DELETE FROM chat_app.organization_members {where}", (w["org"], w["guest"]))
    remaining = db(
        "SELECT user_id FROM chat_app.conversation_participants "
        "WHERE conversation_id = %s",
        (w["conversation"],),
    )
    assert remaining == [{"user_id": w["third"]}]
    states = {
        r["user_id"]
        for r in db(
            "SELECT user_id FROM chat_app.conversation_user_state "
            "WHERE conversation_id = %s",
            (w["conversation"],),
        )
    }
    assert states == {w["owner"], w["third"]}


def test_owner_leaving_revokes_all_participants_of_their_chats(db, world):
    w = world
    # `keeper` owns a second chat in the organization and then leaves it.
    keeper = _user(db, "keeper")
    db(
        "INSERT INTO chat_app.organization_members(organization_id, user_id) "
        "VALUES (%s, %s)",
        (w["org"], keeper),
    )
    mine = _conversation(db, w["workspace"], keeper)
    _participant(db, w["conversation"], w["guest"], w["org"])
    _participant(db, mine, w["guest"], w["org"])
    _state(db, w["conversation"], w["owner"], w["guest"])
    _state(db, mine, keeper, w["guest"])
    assert _count(db, "conversation_user_state", mine) == 2
    db(
        "UPDATE chat_app.organization_members SET is_active = false, left_at = now() "
        "WHERE organization_id = %s AND user_id = %s",
        (w["org"], keeper),
    )
    assert _count(db, "conversation_participants", mine) == 0
    assert _count(db, "conversation_user_state", mine) == 0
    assert _count(db, "conversation_participants", w["conversation"]) == 1
    assert _count(db, "conversation_user_state", w["conversation"]) == 2


def test_owner_membership_deleted_revokes_their_chats(db, world):
    w = world
    keeper = _user(db, "keeper")
    db(
        "INSERT INTO chat_app.organization_members(organization_id, user_id) "
        "VALUES (%s, %s)",
        (w["org"], keeper),
    )
    mine = _conversation(db, w["workspace"], keeper)
    _participant(db, mine, w["guest"], w["org"])
    _state(db, mine, keeper, w["guest"])
    db(
        "DELETE FROM chat_app.organization_members "
        "WHERE organization_id = %s AND user_id = %s",
        (w["org"], keeper),
    )
    assert _count(db, "conversation_participants", mine) == 0
    assert _count(db, "conversation_user_state", mine) == 0


def test_can_read_conversation(db, world):
    w = world
    can = (
        "SELECT chat_app.can_read_conversation(%s, %s) AS ok, "
        "chat_app.can_read_conversation(%s, %s) AS ok2"
    )

    def read(user: str) -> bool:
        return db(can, (user, w["conversation"], user, w["conversation"]))[0]["ok"]

    _participant(db, w["conversation"], w["guest"], w["org"])
    assert read(w["owner"]) and read(w["guest"])
    assert not read(w["third"])
    assert not read(_user(db, "outsider"))
    # A deactivated owner closes the chat to participants too.
    db(
        "UPDATE chat_app.users SET is_active = false WHERE id = %s",
        (w["owner"],),
    )
    assert not read(w["guest"])
    db("UPDATE chat_app.users SET is_active = true WHERE id = %s", (w["owner"],))
    assert read(w["guest"])
    db(
        "UPDATE chat_app.conversations SET deleted_at = now() WHERE id = %s",
        (w["conversation"],),
    )
    assert not read(w["owner"]) and not read(w["guest"])


def test_turn_author_is_nullable_and_checked(pg, db, world):
    w = world
    _link(pg, w["conversation"], _file(db, w["owner"]))
    assert db(
        "SELECT author_user_id FROM chat_app.turns WHERE conversation_id = %s",
        (w["conversation"],),
    ) == [{"author_user_id": None}]
    with pytest.raises(psycopg.Error):
        db(
            "INSERT INTO chat_app.turns(conversation_id, role, status, content, "
            "author_user_id) VALUES (%s, 'assistant', 'completed', "
            '\'[{"id":"a","role":"assistant","content":"x"}]\'::jsonb, '
            "'00000000-0000-0000-0000-000000000000')",
            (w["conversation"],),
        )


@pytest.fixture
def hosted(db: Query, world):
    """A chat owned by a plain member, who may leave (the org creator may not)."""
    host = _user(db, "host")
    db(
        "INSERT INTO chat_app.organization_members(organization_id, user_id) "
        "VALUES (%s, %s)",
        (world["org"], host),
    )
    conversation = _conversation(db, world["workspace"], host)
    return {**world, "host": host, "conversation": conversation}


def _connect(pg: psycopg.Connection) -> psycopg.Connection:
    connection = psycopg.connect(pg.info.dsn, autocommit=False)
    connection.execute("SET lock_timeout = '15s'")
    connection.commit()
    return connection


def _wait_for_lock_wait(pg: psycopg.Connection) -> None:
    for _ in range(100):
        row = pg.execute(
            "SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock' "
            "AND datname = current_database()"
        ).fetchone()
        if row is not None and row[0]:
            return
        time.sleep(0.05)
    raise AssertionError("the second transaction never waited for a lock")


_DEACTIVATE = (
    "UPDATE chat_app.organization_members SET is_active = false, left_at = now() "
    "WHERE organization_id = %s AND user_id = %s"
)
_INVITE = (
    "INSERT INTO chat_app.conversation_participants"
    "(conversation_id, user_id, organization_id) VALUES (%s, %s, %s)"
)


def _run_in_thread(
    connection: psycopg.Connection, statement: LiteralString, params: tuple
) -> tuple[threading.Thread, list[BaseException]]:
    errors: list[BaseException] = []

    def work() -> None:
        try:
            connection.execute(statement, params)
            connection.commit()
        except psycopg.Error as error:
            errors.append(error)
            connection.rollback()

    thread = threading.Thread(target=work)
    thread.start()
    return thread, errors


@pytest.mark.parametrize("who", ["guest", "host"])
def test_invite_waits_for_concurrent_deactivation(pg, db, hosted, who):
    """A grant racing a deactivation is refused, so reactivation restores nothing."""
    w = hosted
    deactivating, inviting = _connect(pg), _connect(pg)
    try:
        deactivating.execute(_DEACTIVATE, (w["org"], w[who]))
        thread, errors = _run_in_thread(
            inviting, _INVITE, (w["conversation"], w["guest"], w["org"])
        )
        _wait_for_lock_wait(pg)
        deactivating.commit()
        thread.join(timeout=20)
        assert not thread.is_alive()
    finally:
        deactivating.close()
        inviting.close()
    assert len(errors) == 1
    db(
        "UPDATE chat_app.organization_members SET is_active = true, left_at = NULL "
        "WHERE organization_id = %s AND user_id = %s",
        (w["org"], w[who]),
    )
    assert _count(db, "conversation_participants", w["conversation"]) == 0


@pytest.mark.parametrize("who", ["guest", "host"])
def test_deactivation_waits_for_concurrent_invite(pg, db, hosted, who):
    """A deactivation racing a grant revokes it once the grant commits."""
    w = hosted
    inviting, deactivating = _connect(pg), _connect(pg)
    try:
        inviting.execute(_INVITE, (w["conversation"], w["guest"], w["org"]))
        thread, errors = _run_in_thread(deactivating, _DEACTIVATE, (w["org"], w[who]))
        _wait_for_lock_wait(pg)
        inviting.commit()
        thread.join(timeout=20)
        assert not thread.is_alive()
    finally:
        inviting.close()
        deactivating.close()
    assert errors == []
    assert _count(db, "conversation_participants", w["conversation"]) == 0
    db(
        "UPDATE chat_app.organization_members SET is_active = true, left_at = NULL "
        "WHERE organization_id = %s AND user_id = %s",
        (w["org"], w[who]),
    )
    assert _count(db, "conversation_participants", w["conversation"]) == 0
    assert not db(
        "SELECT chat_app.can_read_conversation(%s, %s) AS ok",
        (w["guest"], w["conversation"]),
    )[0]["ok"]


def test_inactive_owner_cannot_grant(db, hosted):
    w = hosted
    db(_DEACTIVATE, (w["org"], w["host"]))
    with pytest.raises(psycopg.Error):
        _participant(db, w["conversation"], w["guest"], w["org"])


def test_copy_of_snapshot_maps_participant_file_to_independent_object(pg, db, world):
    w = world
    _participant(db, w["conversation"], w["guest"], w["org"])
    source = _file(db, w["guest"], w["workspace"])
    _link(pg, w["conversation"], source)
    share = db(
        "INSERT INTO chat_app.conversation_shares(source_conversation_id, "
        "workspace_id, created_by, mode, organization_id, link_token_hash) "
        "VALUES (%s, %s, %s, 'organization', %s, %s) RETURNING id",
        (w["conversation"], w["workspace"], w["owner"], w["org"], "b" * 64),
    )[0]["id"]
    snapshot = db(
        "INSERT INTO chat_app.share_snapshots(share_id, workspace_id, version, title) "
        "VALUES (%s, %s, 1, 't') RETURNING id",
        (share, w["workspace"]),
    )[0]["id"]
    db(
        "INSERT INTO chat_app.share_snapshot_files(snapshot_id, workspace_id, "
        "stored_file_id) VALUES (%s, %s, %s)",
        (snapshot, w["workspace"], source),
    )
    turn = db(
        "INSERT INTO chat_app.share_snapshot_turns(snapshot_id, role, content, "
        "original_created_at) VALUES (%s, 'user', %s::jsonb, now()) RETURNING id",
        (
            snapshot,
            json.dumps([{"id": "m1", "role": "user", "content": "hi"}]),
        ),
    )[0]["id"]
    db(
        "UPDATE chat_app.share_snapshots SET current_turn_id = %s, "
        "sealed_at = now() WHERE id = %s",
        (turn, snapshot),
    )
    db(
        "UPDATE chat_app.conversation_shares SET current_snapshot_id = %s "
        "WHERE id = %s",
        (snapshot, share),
    )
    # `third` copies the snapshot into a new empty chat of their own.
    target_chat = _conversation(db, w["workspace"], w["third"])
    job = db(
        "INSERT INTO chat_app.conversation_copy_jobs(requested_by, snapshot_id, "
        "target_workspace_id, target_conversation_id, client_request_id) "
        "VALUES (%s, %s, %s, %s, 'req-1') RETURNING id",
        (w["third"], snapshot, w["workspace"], target_chat),
    )[0]["id"]
    mapping = (
        "INSERT INTO chat_app.conversation_copy_files(job_id, source_stored_file_id, "
        "target_stored_file_id) VALUES (%s, %s, %s)"
    )
    # Reusing the participant's own object as the target is refused.
    with pytest.raises(psycopg.Error):
        db(mapping, (job, source, source))
    # So is an independent object that the copier did not upload.
    with pytest.raises(psycopg.Error):
        db(mapping, (job, source, _file(db, w["guest"])))
    # The copier's own independent object with the same bytes is accepted.
    target = _file(db, w["third"])
    db(mapping, (job, source, target))
    assert (
        db(
            "SELECT count(*) AS n FROM chat_app.conversation_copy_files "
            "WHERE job_id = %s AND target_stored_file_id = %s",
            (job, target),
        )[0]["n"]
        == 1
    )


def test_unattached_file_of_other_workspace_is_refused(pg, db, world):
    """A guest's unattached file of workspace B cannot be linked into chat A."""
    w = world
    _participant(db, w["conversation"], w["guest"], w["org"])
    guest_org, other_workspace = _org(db, w["guest"])
    assert guest_org != w["org"]
    here = _file(db, w["guest"], w["workspace"])
    there = _file(db, w["guest"], other_workspace)
    unkeyed = _file(db, w["guest"])
    for refused in (there, unkeyed):
        with pytest.raises(
            psycopg.errors.RaiseException, match="belong to the conversation workspace"
        ):
            _link(pg, w["conversation"], refused)
    _link(pg, w["conversation"], here)
    # A temp-upload key, or a final key of another file id, is not accepted.
    temp_key = (
        f"private/temp/uploads/workspaces/{w['workspace']}/users/{w['guest']}/"
        f"{uuid.uuid4()}"
    )
    other_id_key = f"private/workspaces/{w['workspace']}/files/{uuid.uuid4()}"
    prefix_only = f"private/workspaces/{w['workspace']}/files/{uuid.uuid4()}.bak"
    for key in (temp_key, other_id_key, prefix_only):
        with pytest.raises(
            psycopg.errors.RaiseException, match="belong to the conversation workspace"
        ):
            _link(pg, w["conversation"], _file(db, w["guest"], key=key))
    # A file already attached stays valid after its uploader is removed.
    db(
        "DELETE FROM chat_app.conversation_participants WHERE user_id = %s",
        (w["guest"],),
    )
    assert _count(db, "conversation_participants", w["conversation"]) == 0
    _link(pg, w["conversation"], here)


def test_user_state_write_waits_for_concurrent_deactivation(pg, db, hosted):
    """A guest's pin racing the owner's deactivation never survives it."""
    w = hosted
    _participant(db, w["conversation"], w["guest"], w["org"])
    pinning, deactivating = _connect(pg), _connect(pg)
    pin = (
        "INSERT INTO chat_app.conversation_user_state"
        "(conversation_id, user_id, organization_id, pinned_at) "
        "VALUES (%s, %s, %s, now())"
    )
    try:
        pinning.execute(pin, (w["conversation"], w["guest"], w["org"]))
        thread, errors = _run_in_thread(
            deactivating, _DEACTIVATE, (w["org"], w["host"])
        )
        _wait_for_lock_wait(pg)
        pinning.commit()
        thread.join(timeout=20)
        assert not thread.is_alive()
    finally:
        pinning.close()
        deactivating.close()
    assert errors == []
    assert _count(db, "conversation_user_state", w["conversation"]) == 0
    assert _count(db, "conversation_participants", w["conversation"]) == 0


def test_user_state_write_after_deactivation_is_refused(pg, db, hosted):
    """The other commit order: a pin that waits is re-checked and refused."""
    w = hosted
    _participant(db, w["conversation"], w["guest"], w["org"])
    deactivating, pinning = _connect(pg), _connect(pg)
    pin = (
        "INSERT INTO chat_app.conversation_user_state"
        "(conversation_id, user_id, organization_id, pinned_at) "
        "VALUES (%s, %s, %s, now())"
    )
    try:
        deactivating.execute(_DEACTIVATE, (w["org"], w["host"]))
        thread, errors = _run_in_thread(
            pinning, pin, (w["conversation"], w["guest"], w["org"])
        )
        _wait_for_lock_wait(pg)
        deactivating.commit()
        thread.join(timeout=20)
        assert not thread.is_alive()
    finally:
        pinning.close()
        deactivating.close()
    assert len(errors) == 1
    assert _count(db, "conversation_user_state", w["conversation"]) == 0


def test_user_state_write_after_chat_delete_is_refused(db, world):
    w = world
    _participant(db, w["conversation"], w["guest"], w["org"])
    db(
        "UPDATE chat_app.conversations SET deleted_at = now() WHERE id = %s",
        (w["conversation"],),
    )
    with pytest.raises(psycopg.Error):
        _state(db, w["conversation"], w["guest"])


_PIN = (
    "INSERT INTO chat_app.conversation_user_state"
    "(conversation_id, user_id, organization_id, pinned_at) "
    "VALUES (%s, %s, %s, now())"
)


def test_owner_pin_waits_for_concurrent_owner_deactivation(pg, db, hosted):
    """The owner's pin racing the owner's own deactivation never survives it."""
    w = hosted
    pinning, deactivating = _connect(pg), _connect(pg)
    try:
        pinning.execute(_PIN, (w["conversation"], w["host"], w["org"]))
        thread, errors = _run_in_thread(
            deactivating, _DEACTIVATE, (w["org"], w["host"])
        )
        _wait_for_lock_wait(pg)
        pinning.commit()
        thread.join(timeout=20)
        assert not thread.is_alive()
    finally:
        pinning.close()
        deactivating.close()
    assert errors == []
    assert _count(db, "conversation_user_state", w["conversation"]) == 0


def test_owner_pin_after_owner_deactivation_is_refused(pg, db, hosted):
    """The other commit order: the owner's pin waits, is re-checked, refused."""
    w = hosted
    deactivating, pinning = _connect(pg), _connect(pg)
    try:
        deactivating.execute(_DEACTIVATE, (w["org"], w["host"]))
        thread, errors = _run_in_thread(
            pinning, _PIN, (w["conversation"], w["host"], w["org"])
        )
        _wait_for_lock_wait(pg)
        deactivating.commit()
        thread.join(timeout=20)
        assert not thread.is_alive()
    finally:
        pinning.close()
        deactivating.close()
    assert len(errors) == 1
    assert _count(db, "conversation_user_state", w["conversation"]) == 0


def test_owner_pin_on_deleted_chat_is_refused_and_reactivation_restores_nothing(
    db, hosted
):
    w = hosted
    _state(db, w["conversation"], w["host"])
    db(
        "UPDATE chat_app.organization_members SET is_active = false "
        "WHERE organization_id = %s AND user_id = %s",
        (w["org"], w["host"]),
    )
    assert _count(db, "conversation_user_state", w["conversation"]) == 0
    db(
        "UPDATE chat_app.organization_members SET is_active = true "
        "WHERE organization_id = %s AND user_id = %s",
        (w["org"], w["host"]),
    )
    assert _count(db, "conversation_user_state", w["conversation"]) == 0
    _state(db, w["conversation"], w["host"])  # a fresh pin works again
    db(
        "UPDATE chat_app.conversations SET deleted_at = now() WHERE id = %s",
        (w["conversation"],),
    )
    assert _count(db, "conversation_user_state", w["conversation"]) == 0
    with pytest.raises(
        psycopg.errors.RaiseException, match="conversation that is not deleted"
    ):
        _state(db, w["conversation"], w["host"])


def test_personal_workspace_owner_state_is_supported(db, world):
    w = world
    personal = db(
        "SELECT id FROM chat_app.workspaces WHERE personal_user_id = %s", (w["owner"],)
    )[0]["id"]
    chat = _conversation(db, personal, w["owner"])
    _state(db, chat, w["owner"])
    assert _count(db, "conversation_user_state", chat) == 1
    with pytest.raises(psycopg.errors.RaiseException, match="owner or a participant"):
        _state(db, chat, w["guest"])


def test_guest_can_delete_own_folder_after_owner_account_is_disabled(db, world):
    """Folder cleanup (SET NULL) must not depend on the owner staying active."""
    w = world
    _participant(db, w["conversation"], w["guest"], w["org"])
    folder = db(
        "INSERT INTO chat_app.conversation_folders(workspace_id, owner_user_id, name) "
        "VALUES (%s, %s, 'f') RETURNING id",
        (w["workspace"], w["guest"]),
    )[0]["id"]
    db(
        "INSERT INTO chat_app.conversation_user_state"
        "(conversation_id, user_id, organization_id, pinned_at, archived_at, folder_id)"
        " VALUES (%s, %s, %s, now(), now(), %s)",
        (w["conversation"], w["guest"], w["org"], folder),
    )
    before = db(
        "SELECT pinned_at, archived_at FROM chat_app.conversation_user_state "
        "WHERE user_id = %s",
        (w["guest"],),
    )
    db("UPDATE chat_app.users SET is_active = false WHERE id = %s", (w["owner"],))
    db("DELETE FROM chat_app.conversation_folders WHERE id = %s", (folder,))
    after = db(
        "SELECT pinned_at, archived_at, folder_id FROM "
        "chat_app.conversation_user_state WHERE user_id = %s",
        (w["guest"],),
    )
    assert [(r["pinned_at"], r["archived_at"]) for r in after] == [
        (r["pinned_at"], r["archived_at"]) for r in before
    ]
    assert after[0]["folder_id"] is None
    # Assigning a folder or changing state is still checked against the owner.
    other = db(
        "INSERT INTO chat_app.conversation_folders(workspace_id, owner_user_id, name) "
        "VALUES (%s, %s, 'g') RETURNING id",
        (w["workspace"], w["guest"]),
    )[0]["id"]
    statements = (
        (
            "UPDATE chat_app.conversation_user_state SET folder_id = %s "
            "WHERE user_id = %s",
            (other, w["guest"]),
        ),
        (
            "UPDATE chat_app.conversation_user_state SET pinned_at = NULL "
            "WHERE user_id = %s",
            (w["guest"],),
        ),
    )
    for statement, params in statements:
        with pytest.raises(
            psycopg.errors.RaiseException, match="active organization members"
        ):
            db(statement, params)
