"""Tool registry (database decisions §4, use case T07).

Each tool has a `ToolSpec` (`registry.py`) and permission `tool.<name>`
(`authorization/catalog.py`). A turn's agent is built with the tools the
member may use when the turn starts (`registry.offered`: the grant, the
spec's other permissions, its service configured), so the model never sees
the others; `permissions.ToolPermissionMiddleware` checks every call again
right before it runs.

Two things pause a turn (database phase 4): `ask_user`, always offered, and a
tool configured to need approval. Both call `interrupt()` before anything with
an effect, because LangGraph reruns the interrupted node from its start.

To add a tool: write it in its own module (`@tool(parse_docstring=True)`, one
`Args:` line per parameter), list its `ToolSpec` in `_SPECS` and give it a
permission in `authorization/catalog.py`. A refusal is a `results.ToolError`.
"""

from langchain_core.tools import BaseTool

from app.modules.ai.tools import skills, web
from app.modules.ai.tools.clock import get_current_time
from app.modules.ai.tools.files import create_file
from app.modules.ai.tools.interaction import ask_user
from app.modules.ai.tools.registry import TOOL_RESOURCE, ToolSpec

__all__ = ["INTERACTION_TOOLS", "SPECS_BY_NAME", "TOOLS", "TOOL_RESOURCE"]

_SPECS = [ToolSpec(get_current_time), ToolSpec(create_file), *web.SPECS, *skills.SPECS]

SPECS_BY_NAME: dict[str, ToolSpec] = {spec.name: spec for spec in _SPECS}
if len(SPECS_BY_NAME) != len(_SPECS):
    raise RuntimeError("Two tools share a name")

TOOLS: dict[str, BaseTool] = {name: spec.tool for name, spec in SPECS_BY_NAME.items()}

#: Offered to every turn, outside the permission catalog: they act on nothing.
INTERACTION_TOOLS: dict[str, BaseTool] = {ask_user.name: ask_user}
