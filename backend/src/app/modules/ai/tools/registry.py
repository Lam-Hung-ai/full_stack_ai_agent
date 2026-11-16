"""What a tool needs before a turn may offer it (use case T07).

Two layers: grant `tool.<name>` says the member may use the tool at all, and
`requires` lists the other permissions the work behind it needs (for a tool
that reads data of a module, that module's read permission). A tool is
offered only when both hold and its service is configured, so the model never
proposes a call that is bound to be refused; `permissions` checks again right
before each call.
"""

from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass

from langchain_core.tools import BaseTool

#: Permission resource of every tool; the action is the tool name.
TOOL_RESOURCE = "tool"


@dataclass(frozen=True)
class ToolSpec:
    #: Its name is the action of permission `tool.<name>`.
    tool: BaseTool
    #: Permissions (`resource.action`) the member must all hold.
    requires: frozenset[str] = frozenset()
    #: Of these, the member must hold at least one (a tool whose permission
    #: depends on an argument).
    requires_any: frozenset[str] = frozenset()
    #: Whether the service behind the tool is configured (a web search needs
    #: a provider); a tool that is not is neither offered nor run.
    available: Callable[[], bool] | None = None

    @property
    def name(self) -> str:
        return self.tool.name


def usable(spec: ToolSpec, granted: Collection[str]) -> bool:
    """Whether a member holding the permission keys `granted` may use it."""
    keys = set(granted)
    return (
        (spec.available is None or spec.available())
        and f"{TOOL_RESOURCE}.{spec.name}" in keys
        and spec.requires <= keys
        and (not spec.requires_any or bool(spec.requires_any & keys))
    )


def offered(specs: Mapping[str, ToolSpec], granted: Collection[str]) -> frozenset[str]:
    """Names of the tools a turn of this member gets."""
    keys = set(granted)
    return frozenset(name for name, spec in specs.items() if usable(spec, keys))
