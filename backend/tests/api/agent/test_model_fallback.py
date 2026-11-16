"""A failing model call moves on to the next model of the chain (QD-37),
and a turn has a ceiling on its run time."""

from langchain_core.messages import AIMessage

from tests.fixtures.ai import scripted
from tests.support.chat import body, history, new_conversation, send


async def test_turn_answers_with_the_fallback_when_the_model_fails(
    client, make_user, login, scripted_model
):
    fallback = scripted("Trả lời từ model dự phòng")
    scripted_model("không tới được", fail_after_words=0, fallbacks=[fallback])
    user = make_user("an@example.com")
    headers = await login(user)
    conversation_id = await new_conversation(client, user, headers)

    status, events = await send(client, conversation_id, headers, body("Chào"))

    assert status == 200
    assert events[-1]["type"] == "RUN_FINISHED"
    assistant = (await history(client, conversation_id, headers))["data"][-1]
    assert assistant["status"] == "completed"
    assert assistant["content"][-1]["content"] == "Trả lời từ model dự phòng"
    # The fallback runs with the same tools the turn offered.
    assert any("get_current_time" in names for names in fallback.bound_tools)


async def test_turn_fails_when_every_model_fails(
    client, make_user, login, scripted_model
):
    fallback = scripted("không tới được", fail_after_words=0)
    scripted_model("không tới được", fail_after_words=0, fallbacks=[fallback])
    user = make_user("an@example.com")
    headers = await login(user)
    conversation_id = await new_conversation(client, user, headers)

    status, events = await send(client, conversation_id, headers, body("Chào"))

    assert status == 200
    assert events[-1]["type"] == "RUN_ERROR"
    assistant = (await history(client, conversation_id, headers))["data"][-1]
    assert assistant["status"] == "failed"


async def test_a_model_that_failed_is_skipped_for_the_rest_of_the_turn(
    client, make_user, login, scripted_model
):
    fallback = scripted(
        AIMessage(
            content="",
            tool_calls=[{"name": "get_current_time", "args": {}, "id": "call-1"}],
        ),
        "Đã xem giờ",
    )
    primary = scripted_model(
        "không tới được", "không tới được", fail_after_words=0, fallbacks=[fallback]
    )
    user = make_user("an@example.com")
    headers = await login(user)
    conversation_id = await new_conversation(client, user, headers)

    status, events = await send(client, conversation_id, headers, body("Mấy giờ?"))

    assert status == 200
    assistant = (await history(client, conversation_id, headers))["data"][-1]
    assert assistant["status"] == "completed"
    # Two model calls in the turn (before and after the tool); the primary
    # failed the first and was not asked again.
    assert len(primary.prompts) == 1
    assert len(fallback.prompts) == 2


async def test_a_turn_past_its_ceiling_fails_and_frees_its_slot(
    client, make_user, login, scripted_model, monkeypatch
):
    from app.config.settings import get_settings

    monkeypatch.setattr(get_settings(), "turn_timeout_seconds", 0.5)
    scripted_model(" ".join(["chậm"] * 40), word_delay=0.05)
    user = make_user("an@example.com")
    headers = await login(user)
    conversation_id = await new_conversation(client, user, headers)

    status, events = await send(client, conversation_id, headers, body("Chào"))

    assert status == 200
    assert events[-1]["type"] == "RUN_ERROR"
    assistant = (await history(client, conversation_id, headers))["data"][-1]
    assert assistant["status"] == "failed"
    # The slot is back: a new turn runs.
    scripted_model("Nhanh")
    status, events = await send(
        client, conversation_id, headers, body("Lại", parent=assistant["id"])
    )
    assert events[-1]["type"] == "RUN_FINISHED"
