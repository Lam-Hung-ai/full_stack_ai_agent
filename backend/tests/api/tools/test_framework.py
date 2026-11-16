"""The tool framework (S15): specs decide what a turn is offered, a refusal
reaches the model as an error result in Vietnamese (QD-38), and the clock
speaks the app's time zone."""

from datetime import datetime

import pytest
from langchain_core.tools import tool

from app.common.exceptions.handlers import DomainError
from app.modules.ai.tools.registry import ToolSpec
from app.modules.ai.tools.results import ToolError


@tool
def refuse(why: str) -> str:
    """Refuse on purpose (tests)."""
    if why == "tool":
        raise ToolError("Không làm được việc này.")
    raise DomainError(404, "thing_not_found")


@tool
def unconfigured() -> str:
    """A tool whose service is not set up (tests)."""
    return "never"


async def test_a_personal_workspace_is_offered_the_general_tools(
    make_user, login, offered_tools
):
    user = make_user("an@example.com")
    names = await offered_tools(user, await login(user))
    assert {"get_current_time", "create_file", "ask_user"} <= names


async def test_a_tool_without_its_service_or_permission_is_neither_offered_nor_run(
    make_user, login, offered_tools, call_tool, extra_tool
):
    extra_tool(ToolSpec(unconfigured, available=lambda: False))
    user = make_user("an@example.com")
    headers = await login(user)

    assert "unconfigured" not in await offered_tools(user, headers)
    with pytest.raises(ToolError, match="Bạn không có quyền dùng công cụ này."):
        await call_tool("unconfigured", {}, user=user, headers=headers)

    extra_tool(ToolSpec(unconfigured, requires=frozenset({"report.read"})))
    assert "unconfigured" not in await offered_tools(user, headers)


@pytest.mark.parametrize(
    ("why", "said"),
    [
        ("tool", "Không làm được việc này."),
        ("service", "Không tìm thấy dữ liệu này, hoặc bạn không có quyền xem."),
    ],
)
async def test_a_refusal_is_an_error_result_not_a_failed_turn(
    make_user, login, call_tool, extra_tool, why, said
):
    extra_tool(ToolSpec(refuse))
    user = make_user("an@example.com")

    with pytest.raises(ToolError) as refused:
        await call_tool("refuse", {"why": why}, user=user, headers=await login(user))
    assert str(refused.value) == said


async def test_the_clock_gives_the_local_time_and_the_day(make_user, login, call_tool):
    user = make_user("an@example.com")
    result = await call_tool(
        "get_current_time", {}, user=user, headers=await login(user)
    )

    now = datetime.fromisoformat(result["now"])
    offset = now.utcoffset()
    assert offset is not None and offset.total_seconds() == 7 * 3600
    assert result["day_label"].endswith(now.strftime("%d/%m/%Y"))
