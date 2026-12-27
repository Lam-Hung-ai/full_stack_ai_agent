"""Sending a question: one turn per request, run apart from HTTP, saved at the end."""

import asyncio
import json
from uuid import uuid4, uuid7

import pytest
from langchain_core.messages import AIMessage

from tests.support.chat import body, history, new_conversation, send


async def test_turn_streams_and_is_saved(client, make_user, login, scripted_model):
    scripted_model("Xin chào bạn")
    user = make_user("an@example.com")
    headers = await login(user)
    conversation_id = await new_conversation(client, user, headers)
    turn_id = uuid7()

    status, events = await send(
        client, conversation_id, headers, body("  Chào ai  ", turn_id=turn_id)
    )
    assert status == 200
    types = [event["type"] for event in events]
    assert types[0] == "RUN_STARTED" and types[-1] == "RUN_FINISHED"
    assert events[0]["threadId"] == conversation_id
    custom = [event["value"] for event in events if event["type"] == "CUSTOM"]
    assert [value["status"] for value in custom] == ["running", "completed"]
    assert custom[0]["userTurnId"] == str(turn_id)
    text = "".join(e["delta"] for e in events if e["type"] == "TEXT_MESSAGE_CONTENT")
    assert text == "Xin chào bạn"

    saved = await history(client, conversation_id, headers)
    user_row, assistant_row = saved["data"]
    assert saved["current_turn_id"] == assistant_row["id"]
    assert assistant_row["id"] == custom[0]["assistantTurnId"]
    assert user_row["content"] == [
        {"id": str(turn_id), "role": "user", "content": "Chào ai"}
    ]
    assert user_row["status"] == "completed"
    assert assistant_row["status"] == "completed"
    assert assistant_row["parent_turn_id"] == str(turn_id)
    assert [m["role"] for m in assistant_row["content"]] == ["assistant"]
    assert assistant_row["content"][0]["content"] == "Xin chào bạn"
    # The UI shows how long the answer took from these two.
    assert assistant_row["updated_at"] >= assistant_row["created_at"]
    assert assistant_row["work_seconds"] >= 0
    assert user_row["work_seconds"] is None

    conversation = (
        await client.get(f"/api/v1/conversations/{conversation_id}", headers=headers)
    ).json()
    assert conversation["title"] == "Chào ai"
    assert conversation["active_assistant"] is None


async def test_next_turn_gets_the_branch_as_context(
    client, make_user, login, scripted_model
):
    model = scripted_model("Một", "Hai")
    user = make_user("an@example.com")
    headers = await login(user)
    conversation_id = await new_conversation(client, user, headers)
    await send(client, conversation_id, headers, body("Câu một"))
    parent = (await history(client, conversation_id, headers))["current_turn_id"]

    status, _ = await send(client, conversation_id, headers, body("Câu hai", parent))
    assert status == 200
    last_prompt = [message.content for message in model.prompts[-1]]
    assert last_prompt[-3:] == ["Câu một", "Một", "Câu hai"]
    rows = (await history(client, conversation_id, headers))["data"]
    assert [row["role"] for row in rows] == ["user", "assistant", "user", "assistant"]


async def test_parent_rules(client, db, make_user, login, scripted_model):
    scripted_model("A")
    user = make_user("an@example.com")
    headers = await login(user)
    conversation_id = await new_conversation(client, user, headers)
    await send(client, conversation_id, headers, body("Câu một"))
    rows = (await history(client, conversation_id, headers))["data"]

    status, error = await send(client, conversation_id, headers, body("lạc", None))
    assert (status, error["error"]["code"]) == (409, "parent_required")
    status, error = await send(
        client, conversation_id, headers, body("x", rows[0]["id"])
    )
    assert (status, error["error"]["code"]) == (409, "invalid_parent")
    status, error = await send(
        client, conversation_id, headers, body("x", rows[1]["id"], uuid4())
    )
    assert status == 422  # a UUIDv4 turn id
    status, error = await send(
        client, conversation_id, headers, body("x", rows[1]["id"], rows[0]["id"])
    )
    assert (status, error["error"]["code"]) == (409, "turn_id_conflict")


async def test_one_active_assistant_per_conversation(
    client, db, make_user, login, scripted_model
):
    scripted_model("A")
    user = make_user("an@example.com")
    headers = await login(user)
    conversation_id = await new_conversation(client, user, headers)
    await send(client, conversation_id, headers, body("Câu một"))
    parent = (await history(client, conversation_id, headers))["current_turn_id"]
    # A second turn still running in another tab.
    db(
        "INSERT INTO chat_app.turns "
        "(conversation_id, parent_turn_id, role, status) "
        "VALUES (%s, %s, 'assistant', 'running')",
        (conversation_id, parent),
    )
    status, error = await send(
        client, conversation_id, headers, body("Câu hai", parent)
    )
    assert (status, error["error"]["code"]) == (409, "assistant_active")


async def test_failed_turn_keeps_partial_content(
    client, make_user, login, scripted_model
):
    scripted_model("một hai ba bốn năm", fail_after_words=2)
    user = make_user("an@example.com")
    headers = await login(user)
    conversation_id = await new_conversation(client, user, headers)

    status, events = await send(client, conversation_id, headers, body("Hỏi"))
    assert status == 200
    assert events[-1]["type"] == "RUN_ERROR"
    assert events[-1]["code"] == "agent_run_failed"
    assert "provider exploded" not in json.dumps(events)
    custom = [event["value"]["status"] for event in events if event["type"] == "CUSTOM"]
    assert custom == ["running", "failed"]

    assistant = (await history(client, conversation_id, headers))["data"][-1]
    assert assistant["status"] == "failed"
    assert assistant["content"][0]["content"] == "một "


async def test_leaving_the_stream_does_not_stop_the_turn(
    client, make_user, login, scripted_model
):
    scripted_model("Câu trả lời khá dài cho bài kiểm tra")
    user = make_user("an@example.com")
    headers = await login(user)
    conversation_id = await new_conversation(client, user, headers)

    async with client.stream(
        "POST",
        f"/api/v1/conversations/{conversation_id}/turns",
        json=body("Hỏi"),
        headers=headers,
    ) as response:
        async for line in response.aiter_lines():
            if line.startswith("data:"):
                break  # the browser tab closes after the first event

    for _ in range(100):
        rows = (await history(client, conversation_id, headers))["data"]
        if rows and rows[-1]["status"] == "completed":
            break
        await asyncio.sleep(0.05)
    assert rows[-1]["status"] == "completed"
    assert rows[-1]["content"][0]["content"] == "Câu trả lời khá dài cho bài kiểm tra"


async def test_input_validation(client, make_user, login, scripted_model):
    scripted_model("A")
    user = make_user("an@example.com")
    headers = await login(user)
    conversation_id = await new_conversation(client, user, headers)

    status, error = await send(client, conversation_id, headers, body("   "))
    assert (status, error["error"]["code"]) == (422, "empty_turn")
    payload = body("x")
    payload["turn"]["file_ids"] = [str(uuid4())]
    status, error = await send(client, conversation_id, headers, payload)
    # An id that is not an upload of this user and workspace.
    assert (status, error["error"]["code"]) == (422, "invalid_file")


async def test_cannot_send_to_someone_elses_conversation(
    client, make_user, login, scripted_model
):
    scripted_model("A")
    alice = make_user("alice@example.com")
    bob = make_user("bob@example.com")
    conversation_id = await new_conversation(client, alice, await login(alice))
    status, error = await send(client, conversation_id, await login(bob), body("x"))
    assert (status, error["error"]["code"]) == (404, "conversation_not_found")


@pytest.fixture
def lose_database(db, monkeypatch):
    """PostgreSQL drops the connection that saves an answer, `times` times."""
    from sqlalchemy import text

    from app.modules.conversations import turns
    from app.modules.conversations.turn_repository import TurnRepository

    monkeypatch.setattr(turns, "SAVE_RETRY_SECONDS", (0, 0, 0))
    save, lost = TurnRepository.set_status, []

    def install(times: int, *, when: str = "completed", after_commit: bool = False):
        async def failing(self, *, turn_id, status, **values):
            if status != when or len(lost) >= times:
                return await save(self, turn_id=turn_id, status=status, **values)
            if after_commit:
                # The commit reached the database, its answer never came back.
                await save(self, turn_id=turn_id, status=status, **values)
                await self._session.commit()
            lost.extend(db("SELECT * FROM chat_app.turns WHERE id = %s", (turn_id,)))
            await self._session.execute(
                text("SELECT pg_terminate_backend(pg_backend_pid())")
            )

        monkeypatch.setattr(TurnRepository, "set_status", failing)
        return lost

    return install


async def test_an_answer_is_saved_again_after_the_database_failed(
    client, make_user, login, scripted_model, lose_database
):
    scripted_model("Câu trả lời", "Tiếp")
    user = make_user("an@example.com")
    headers = await login(user)
    conversation_id = await new_conversation(client, user, headers)
    lost = lose_database(3)

    _, events = await send(client, conversation_id, headers, body("Hỏi"))

    assert len(lost) == 3
    assert events[-1]["type"] == "RUN_FINISHED"
    answer = (await history(client, conversation_id, headers))["data"][-1]
    assert answer["status"] == "completed"
    assert answer["content"][0]["content"] == "Câu trả lời"
    status, _ = await send(client, conversation_id, headers, body("Nữa", answer["id"]))
    assert status == 200


async def test_saving_an_answer_is_given_up_in_the_end(
    client, make_user, login, scripted_model, lose_database
):
    scripted_model("Câu trả lời")
    user = make_user("an@example.com")
    headers = await login(user)
    conversation_id = await new_conversation(client, user, headers)
    lost = lose_database(100)

    _, events = await send(client, conversation_id, headers, body("Hỏi"))

    assert len(lost) == 4
    assert events[-1]["code"] == "persist_failed"


async def test_a_question_that_was_saved_is_not_saved_twice(
    client, make_user, login, scripted_model, lose_database
):
    """The connection broke after the commit: the user may have the question,
    and may even have answered it, before the turn is saved again."""
    call = {"name": "ask_user", "args": {"questions": [{"question": "Mấy giờ?"}]}}
    scripted_model(AIMessage(content="", tool_calls=[{**call, "id": "call_1"}]))
    user = make_user("an@example.com")
    headers = await login(user)
    conversation_id = await new_conversation(client, user, headers)
    lost = lose_database(1, when="requires_action", after_commit=True)

    _, events = await send(client, conversation_id, headers, body("Đặt lịch"))

    assert events[-1]["type"] == "RUN_FINISHED"
    waiting = (await history(client, conversation_id, headers))["data"][-1]
    assert waiting["status"] == "requires_action"
    assert waiting["content"] == lost[0]["content"]
