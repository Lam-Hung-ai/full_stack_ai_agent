"""Stopping an assistant keeps what it produced and frees the chat."""

import asyncio

import pytest

from tests.api.conversations.test_connect import wait_for
from tests.support.chat import body, history, new_conversation, send
from tests.support.transactions import open_transactions


def stop_url(conversation_id, turn_id):
    return f"/api/v1/conversations/{conversation_id}/turns/{turn_id}/stop"


async def test_stop_keeps_the_partial_answer(client, make_user, login, scripted_model):
    model = scripted_model(
        "một hai ba bốn năm sáu bảy tám chín mười", "Tiếp", word_delay=0.05
    )
    user = make_user("an@example.com")
    headers = await login(user)
    conversation_id = await new_conversation(client, user, headers)

    turn = asyncio.create_task(send(client, conversation_id, headers, body("Đếm")))
    for _ in range(200):
        if model.streamed_words >= 3:
            break
        await asyncio.sleep(0.01)
    conversation = (
        await client.get(f"/api/v1/conversations/{conversation_id}", headers=headers)
    ).json()
    assistant_id = conversation["active_assistant"]["id"]

    response = await client.post(
        stop_url(conversation_id, assistant_id), headers=headers
    )
    assert response.status_code == 200
    assert response.json() == {"id": assistant_id, "status": "cancelled"}

    status, events = await turn
    assert status == 200
    custom = [e["value"]["status"] for e in events if e["type"] == "CUSTOM"]
    assert custom[-1] == "cancelled"
    assert events[-1]["type"] == "RUN_FINISHED"
    assert events[-1]["outcome"] == {"type": "cancelled"}
    # Every span the stop cut off is closed before the end (client verifier).
    opened = [e for e in events if e["type"] in ("TEXT_MESSAGE_START", "STEP_STARTED")]
    closed = [e for e in events if e["type"] in ("TEXT_MESSAGE_END", "STEP_FINISHED")]
    assert len(opened) == len(closed)

    saved = (await history(client, conversation_id, headers))["data"][-1]
    assert saved["status"] == "cancelled"
    partial = saved["content"][0]["content"]
    assert partial.startswith("một") and "mười" not in partial

    # The chat takes the next question right away.
    status, _ = await send(client, conversation_id, headers, body("Tiếp", assistant_id))
    assert status == 200


async def test_stop_after_the_end_changes_nothing(
    client, make_user, login, scripted_model
):
    scripted_model("Xong")
    user = make_user("an@example.com")
    headers = await login(user)
    conversation_id = await new_conversation(client, user, headers)
    await send(client, conversation_id, headers, body("Hỏi"))
    question, answer = (await history(client, conversation_id, headers))["data"]

    response = await client.post(
        stop_url(conversation_id, answer["id"]), headers=headers
    )
    assert response.json() == {"id": answer["id"], "status": "completed"}
    response = await client.post(
        stop_url(conversation_id, question["id"]), headers=headers
    )
    assert response.json()["error"]["code"] == "turn_not_found"


async def test_stop_frees_a_turn_orphaned_by_a_restart(
    client, db, make_user, login, scripted_model
):
    scripted_model("A")
    user = make_user("an@example.com")
    headers = await login(user)
    conversation_id = await new_conversation(client, user, headers)
    await send(client, conversation_id, headers, body("Câu một"))
    parent = (await history(client, conversation_id, headers))["current_turn_id"]
    (question,) = db(
        "INSERT INTO chat_app.turns "
        "(id, conversation_id, parent_turn_id, role, status, content) "
        "VALUES (uuidv7(), %s, %s, 'user', 'completed', "
        '\'[{"id": "q", "role": "user", "content": "Câu hai"}]\') '
        "RETURNING id",
        (conversation_id, parent),
    )
    (orphan,) = db(
        "INSERT INTO chat_app.turns "
        "(conversation_id, parent_turn_id, role, status) "
        "VALUES (%s, %s, 'assistant', 'running') RETURNING id",
        (conversation_id, question["id"]),
    )

    response = await client.post(
        stop_url(conversation_id, orphan["id"]), headers=headers
    )
    assert response.json() == {"id": str(orphan["id"]), "status": "cancelled"}
    conversation = (
        await client.get(f"/api/v1/conversations/{conversation_id}", headers=headers)
    ).json()
    assert conversation["active_assistant"] is None


async def test_cannot_stop_someone_elses_turn(client, make_user, login, scripted_model):
    scripted_model("A")
    alice = make_user("alice@example.com")
    bob = make_user("bob@example.com")
    alice_headers = await login(alice)
    conversation_id = await new_conversation(client, alice, alice_headers)
    await send(client, conversation_id, alice_headers, body("Hỏi"))
    answer = (await history(client, conversation_id, alice_headers))["data"][-1]

    response = await client.post(
        stop_url(conversation_id, answer["id"]), headers=await login(bob)
    )
    assert response.status_code == 404


@pytest.fixture
def open_while_stopping(db, monkeypatch):
    """Open transactions each time a turn is asked to stop. Waiting for it may
    take seconds, and saving what it has needs a connection of its own."""
    from app.modules.ai.runtime.runner import Runner

    stop, seen = Runner.stop, []

    async def watched(self, assistant_id, *, timeout):
        seen.append(open_transactions(db))
        return await stop(self, assistant_id, timeout=timeout)

    monkeypatch.setattr(Runner, "stop", watched)
    return seen


@pytest.fixture
async def running_turn(client, make_user, login, scripted_model):
    model = scripted_model("một hai ba bốn năm sáu bảy tám", word_delay=0.05)
    user = make_user("an@example.com")
    headers = await login(user)
    conversation_id = await new_conversation(client, user, headers)
    turn = asyncio.create_task(send(client, conversation_id, headers, body("Đếm")))
    await wait_for(lambda: model.streamed_words >= 2)
    yield conversation_id, headers
    await turn


async def test_no_transaction_is_open_while_a_stopped_turn_is_saved(
    client, running_turn, open_while_stopping
):
    conversation_id, headers = running_turn
    url = f"/api/v1/conversations/{conversation_id}"
    turn = (await client.get(url, headers=headers)).json()["active_assistant"]

    stopped = await client.post(stop_url(conversation_id, turn["id"]), headers=headers)
    assert stopped.json()["status"] == "cancelled"
    assert open_while_stopping == [0]


async def test_no_transaction_is_open_while_a_deleted_chats_turn_is_saved(
    client, running_turn, open_while_stopping
):
    conversation_id, headers = running_turn

    deleted = await client.delete(
        f"/api/v1/conversations/{conversation_id}", headers=headers
    )
    assert deleted.status_code == 204
    assert open_while_stopping == [0]


async def test_no_transaction_is_open_while_another_process_saves_a_stopped_turn(
    client, db, running_turn, monkeypatch
):
    """The owning process was signalled; this one watches the row."""
    from app.modules.ai.runtime.runner import Runner
    from app.modules.conversations import turns

    conversation_id, headers = running_turn
    url = f"/api/v1/conversations/{conversation_id}"
    turn = (await client.get(url, headers=headers)).json()["active_assistant"]
    seen, sleep = [], asyncio.sleep

    async def remote(self, assistant_id, *, timeout):
        return "remote"

    async def watched(seconds):
        seen.append(open_transactions(db))
        await sleep(seconds)

    monkeypatch.setattr(Runner, "stop", remote)
    monkeypatch.setattr(turns.asyncio, "sleep", watched)
    monkeypatch.setattr(turns, "STOP_WAIT_SECONDS", 0.15)
    await client.post(stop_url(conversation_id, turn["id"]), headers=headers)
    monkeypatch.setattr(turns.asyncio, "sleep", sleep)
    assert seen and set(seen) == {0}


async def test_turns_of_a_departed_member_are_stopped_one_transaction_each(
    client,
    db,
    make_user,
    make_organization,
    add_member,
    login,
    open_while_stopping,
):
    """Two turns no process runs any more: cancelling the first must not keep
    its row locked while the second is asked to stop."""
    owner, member = make_user("owner@example.com"), make_user("member@example.com")
    organization_id, workspace_id = make_organization(owner)
    member_id = add_member(organization_id, member)
    for _ in range(2):
        (chat,) = db(
            "INSERT INTO chat_app.conversations (workspace_id, owner_user_id, title) "
            "VALUES (%s, %s, 'Chat') RETURNING id",
            (workspace_id, member.id),
        )
        (question,) = db(
            "INSERT INTO chat_app.turns (id, conversation_id, role, status, content) "
            "VALUES (uuidv7(), %s, 'user', 'completed', "
            '\'[{"id": "q", "role": "user", "content": "Hỏi"}]\') RETURNING id',
            (chat["id"],),
        )
        db(
            "INSERT INTO chat_app.turns "
            "(conversation_id, parent_turn_id, role, status) "
            "VALUES (%s, %s, 'assistant', 'running')",
            (chat["id"], question["id"]),
        )

    removed = await client.delete(
        f"/api/v1/organizations/{organization_id}/members/{member_id}",
        headers=await login(owner),
    )
    assert removed.status_code == 204, removed.text
    assert open_while_stopping == [0, 0]
    left = db("SELECT status FROM chat_app.turns WHERE role = 'assistant'")
    assert left == [{"status": "cancelled"}] * 2
