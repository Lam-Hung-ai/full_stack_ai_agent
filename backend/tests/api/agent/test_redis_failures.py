"""Redis carries only the live view (AGENTS section 18): when it is down or
never answers, turns still run, stop and resume, and requests still end."""

import asyncio

import fakeredis
import pytest
from langchain_core.messages import AIMessage
from redis.asyncio.client import Pipeline

from app.config.settings import get_settings
from app.infrastructure.http import rate_limit
from app.modules.ai.runtime import runner
from app.modules.ai.runtime.live import LiveSettings, LiveStore
from app.modules.conversations import connect
from tests.api.conversations.test_connect import wait_for
from tests.support.chat import body, history, new_conversation, send, stream_turn

ASK = AIMessage(
    content="",
    tool_calls=[
        {
            "name": "ask_user",
            "args": {"questions": [{"question": "Mấy giờ?"}]},
            "id": "call_time",
        }
    ],
)


@pytest.fixture(params=["down", "silent"])
def lose_redis(request, redis_server, monkeypatch):
    """Down: every command fails at once. Silent: no command ever answers."""

    async def never(*_args, **_options):
        await asyncio.Event().wait()

    # From the start: a wait already going on keeps the limit it began with.
    monkeypatch.setattr(runner, "LIVE_WRITE_SECONDS", 0.2)
    monkeypatch.setattr(rate_limit, "REDIS_SECONDS", 0.2)
    monkeypatch.setattr(connect, "LIVE_VIEW_SECONDS", 0.2)

    def lose():
        if request.param == "down":
            redis_server.connected = False
            return
        monkeypatch.setattr(fakeredis.FakeAsyncRedis, "execute_command", never)
        monkeypatch.setattr(Pipeline, "execute", never)

    return lose


@pytest.fixture
async def chat(client, make_user, login):
    user = make_user("an@example.com")
    headers = await login(user)
    return await new_conversation(client, user, headers), headers


async def test_a_turn_pauses_resumes_and_is_saved(
    client, chat, scripted_model, lose_redis
):
    scripted_model(ASK, "Đã đặt lúc 9 giờ")
    conversation_id, headers = chat
    lose_redis()

    async with asyncio.timeout(10):
        status, _ = await send(client, conversation_id, headers, body("Đặt phòng"))
        assert status == 200
        paused = (await history(client, conversation_id, headers))["data"][-1]
        assert paused["status"] == "requires_action"
        (question,) = [m for m in paused["content"] if m["role"] == "activity"]
        answer = {
            "interruptId": question["content"]["interrupt_id"],
            "status": "resolved",
            "payload": {"answers": [{"text": "9 giờ"}]},
        }
        status, events = await stream_turn(
            client,
            f"/api/v1/conversations/{conversation_id}/turns/{paused['id']}/resume",
            headers,
            {"resume": [answer]},
        )

    assert (status, events[-1]["type"]) == (200, "RUN_FINISHED")
    assert (await history(client, conversation_id, headers))["data"][-1][
        "status"
    ] == "completed"


async def test_a_turn_ends_when_its_live_keys_cannot_expire(
    client, chat, scripted_model, monkeypatch, caplog
):
    async def broken(*_args):
        raise ConnectionError("redis went away")

    monkeypatch.setattr(LiveStore, "end", broken)
    scripted_model("Trả lời")
    conversation_id, headers = chat

    status, events = await send(client, conversation_id, headers, body("Hỏi"))

    assert (status, events[-1]["type"]) == (200, "RUN_FINISHED")
    assert (await history(client, conversation_id, headers))["data"][-1][
        "status"
    ] == "completed"
    logged = [record.getMessage() for record in caplog.records]
    assert "chat.live_keys_expire_failed" in logged


async def test_a_turn_is_claimed_again_once_redis_answers(
    client, chat, scripted_model, monkeypatch
):
    # Without an owner, another process takes the running turn for an orphan.
    from app.main import app

    claim = LiveStore.claim
    refused, claimed = [], []

    async def flaky(self, *args):
        if not refused:
            refused.append(args)
            raise ConnectionError("redis went away")
        await claim(self, *args)
        claimed.append(args)

    monkeypatch.setattr(LiveStore, "claim", flaky)
    monkeypatch.setattr(app.state.runner._live, "settings", LiveSettings(owner_ttl=1))
    scripted_model("một hai ba bốn năm", word_delay=0.1)
    conversation_id, headers = chat

    await send(client, conversation_id, headers, body("Hỏi"))

    assert claimed[0] == refused[0]


@pytest.fixture
def orphan(db, chat):
    """A turn still marked running that no process runs any more."""
    (question,) = db(
        "INSERT INTO chat_app.turns (id, conversation_id, role, status, content) "
        "VALUES (uuidv7(), %s, 'user', 'completed', "
        '\'[{"id": "q", "role": "user", "content": "Câu hỏi"}]\') RETURNING id',
        (chat[0],),
    )
    (assistant,) = db(
        "INSERT INTO chat_app.turns (conversation_id, parent_turn_id, role, status) "
        "VALUES (%s, %s, 'assistant', 'running') RETURNING id",
        (chat[0], question["id"]),
    )
    return assistant["id"]


async def test_a_turn_nobody_runs_can_still_be_stopped(
    client, chat, orphan, lose_redis
):
    lose_redis()

    async with asyncio.timeout(10):
        response = await client.post(
            f"/api/v1/conversations/{chat[0]}/turns/{orphan}/stop", headers=chat[1]
        )

    assert response.json() == {"id": str(orphan), "status": "cancelled"}


async def test_opening_a_running_chat_shows_what_is_saved(
    client, chat, orphan, lose_redis
):
    lose_redis()

    async with asyncio.timeout(10):
        status, events = await stream_turn(
            client, f"/api/v1/conversations/{chat[0]}/connect", chat[1]
        )

    assert status == 200
    (snapshot,) = [e for e in events if e["type"] == "MESSAGES_SNAPSHOT"]
    assert [m["content"] for m in snapshot["messages"]] == ["Câu hỏi"]


async def test_following_a_running_turn_ends_cleanly(
    client, chat, scripted_model, lose_redis, monkeypatch
):
    # The page then polls the history until the turn is saved.
    monkeypatch.setattr(connect, "TAIL_BLOCK_MS", 50)
    model = scripted_model("chữ " * 60, word_delay=0.02)
    conversation_id, headers = chat
    turn = asyncio.create_task(send(client, conversation_id, headers, body("Đếm")))

    async with asyncio.timeout(10):
        await wait_for(lambda: model.streamed_words >= 10)
        follower = asyncio.create_task(
            stream_turn(
                client, f"/api/v1/conversations/{conversation_id}/connect", headers
            )
        )
        await wait_for(lambda: model.streamed_words >= 30)
        lose_redis()
        status, events = await follower
        followed = model.streamed_words
        await turn

    assert (status, events[-1]["type"]) == (200, "RUN_FINISHED")
    assert any(e["type"] == "TEXT_MESSAGE_CONTENT" for e in events)
    assert followed < model.streamed_words  # it ended before the turn did
    saved = (await history(client, conversation_id, headers))["data"][-1]
    assert saved["status"] == "completed"


async def test_the_rate_limit_counts_in_memory(client, lose_redis, monkeypatch):
    monkeypatch.setattr(get_settings(), "auth_rate_limit", 2)
    lose_redis()

    async with asyncio.timeout(10):
        answers = [
            await client.post(
                "/api/v1/auth/login", json={"email": "x@example.com", "password": "x"}
            )
            for _ in range(3)
        ]

    assert [a.status_code for a in answers] == [401, 401, 429]
