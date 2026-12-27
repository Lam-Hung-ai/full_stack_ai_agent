"""Run tools the way a turn runs them (S15).

`call_tool` sends a real turn whose scripted model calls one tool: the turn
is built with the tools the member is offered, the permission middleware
checks the call, and the tool runs with the turn's context. `offered_tools`
names the tools a turn of that member is built with. `extra_tool` adds a
tool spec (and its personal-workspace grant) for the test only.
"""

import json
from typing import Any
from uuid import uuid4

import pytest
from langchain_core.messages import AIMessage

from app.modules.ai.tools.results import ToolError
from tests.support.chat import body, history, new_conversation, send


async def _turn(client, user, headers, text: str) -> dict[str, Any]:
    """Send one question in a new chat and return the saved assistant turn."""
    conversation_id = await new_conversation(client, user, headers)
    status, events = await send(client, conversation_id, headers, body(text))
    assert status == 200, events
    return (await history(client, conversation_id, headers))["data"][-1]


@pytest.fixture
def call_tool(client, scripted_model):
    """`await call_tool(name, args, user=, headers=)`: the tool's result, or
    `ToolError` with the text the model got when it was refused."""

    async def call(name: str, args: dict[str, Any], *, user, headers):
        call_id = f"call_{uuid4().hex[:8]}"
        scripted_model(
            AIMessage(
                content="", tool_calls=[{"name": name, "args": args, "id": call_id}]
            ),
            "Xong.",
        )
        turn = await _turn(client, user, headers, f"Dùng {name}")
        assert turn["status"] == "completed", turn
        result = next(
            message
            for message in turn["content"]
            if message["role"] == "tool" and message["toolCallId"] == call_id
        )
        if result.get("error"):
            raise ToolError(result["content"])
        return json.loads(result["content"])

    return call


@pytest.fixture
def offered_tools(client, scripted_model):
    """`await offered_tools(user, headers)`: the tools a turn is built with
    (`ask_user` included)."""

    async def offered(user, headers) -> frozenset[str]:
        model = scripted_model("Chào bạn.")
        await _turn(client, user, headers, "Chào")
        assert model.bound_tools, "the turn never bound its tools"
        return frozenset(model.bound_tools[0])

    return offered


@pytest.fixture
def extra_tool(monkeypatch):
    """`extra_tool(spec)`: offer one more tool, granted in personal workspaces."""
    from app.modules.ai.agents import chat
    from app.modules.ai.agents import registry as agents
    from app.modules.ai.tools import catalog as tools
    from app.modules.authorization import service
    from app.modules.conversations import turns

    def add(spec) -> None:
        specs = {**tools.SPECS_BY_NAME, spec.name: spec}
        every = {**tools.TOOLS, spec.name: spec.tool}
        monkeypatch.setattr(turns, "SPECS_BY_NAME", specs)
        monkeypatch.setattr(chat, "TOOLS", every)
        monkeypatch.setattr(
            service,
            "PERSONAL_ALLOWED",
            service.PERSONAL_ALLOWED | {("tool", spec.name)},
        )
        agents.get_agent.cache_clear()

    yield add
    agents.get_agent.cache_clear()
