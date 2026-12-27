"""The permission gate in front of every tool call (use case T07), and the
place a tool's refusal becomes an error result (QD-38)."""

from collections.abc import Awaitable, Callable
from typing import Any

from langchain.agents.middleware import AgentMiddleware
from langchain.agents.middleware.types import ToolCallRequest
from langchain_core.messages import ToolCall, ToolMessage
from langgraph.types import Command, interrupt

from app.common.errors import DomainError
from app.modules.ai.tools.catalog import INTERACTION_TOOLS
from app.modules.ai.tools.context import TurnContext
from app.modules.ai.tools.interrupts import ToolApproval
from app.modules.ai.tools.results import ToolError, tool_error

DENIED = "Bạn không có quyền dùng công cụ này."
DECLINED = "Người dùng đã từ chối chạy công cụ này."


def _refuse(call: ToolCall, text: str) -> ToolMessage:
    return ToolMessage(
        content=text, tool_call_id=call["id"], name=call["name"], status="error"
    )


class ToolPermissionMiddleware(AgentMiddleware):
    """Refuses a tool call unless the turn's guard allows it now (the grant,
    the spec's permissions, its service), and asks the user first for tools
    in `needs_approval`. Without a guard nothing runs: a turn always sets one,
    so its absence is a bug. A `ToolError` (or a service's `DomainError`)
    raised by the tool becomes an error result, so the model reports the
    refusal instead of the turn failing."""

    def __init__(self, needs_approval: frozenset[str] = frozenset()) -> None:
        super().__init__()
        self.needs_approval = needs_approval

    async def awrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], Awaitable[ToolMessage | Command[Any]]],
    ) -> ToolMessage | Command[Any]:
        call = request.tool_call
        if call["name"] in INTERACTION_TOOLS:
            return await handler(request)
        context = request.runtime.context
        # On resume this node runs again from here, so the grant is checked
        # once more after the approval too.
        if not isinstance(context, TurnContext) or not await context.tool_guard(
            call["name"]
        ):
            return _refuse(call, DENIED)
        if call["name"] in self.needs_approval:
            decision = interrupt(
                ToolApproval(
                    tool_name=call["name"],
                    tool_call_id=call["id"],
                    arguments=call["args"],
                ).model_dump()
            )
            if not (isinstance(decision, dict) and decision.get("approved") is True):
                return _refuse(call, DECLINED)
        try:
            return await handler(request)
        except ToolError as error:
            return _refuse(call, str(error))
        except DomainError as error:
            return _refuse(call, str(tool_error(error)))
