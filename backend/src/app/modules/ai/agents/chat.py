"""The general chat assistant."""

from typing import Any

from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware

from app.config.settings import get_settings
from app.modules.ai.agents.spec import AgentGraph, AgentSpec
from app.modules.ai.models import factory as models
from app.modules.ai.models.fallback import TurnModelFallback
from app.modules.ai.prompts.loader import load_prompt
from app.modules.ai.skills.loader import catalog
from app.modules.ai.tools.catalog import INTERACTION_TOOLS, TOOLS
from app.modules.ai.tools.context import TurnContext
from app.modules.ai.tools.permissions import ToolPermissionMiddleware
from app.modules.ai.tools.skills import READ_SKILL
from app.modules.llm.catalog import ModelChain


def system_prompt(tool_names: frozenset[str]) -> str:
    """The instructions of a turn; the list of skills only when the turn may
    read them and has the tools a skill needs (`skills.catalog`)."""
    skills = catalog(tool_names) if READ_SKILL in tool_names else ""
    return "\n\n".join(part for part in (load_prompt("chat"), skills) if part)


def build(tool_names: frozenset[str], chain: ModelChain | None) -> AgentGraph:
    tools = [TOOLS[name] for name in sorted(tool_names & TOOLS.keys())]
    middleware: list[AgentMiddleware[Any, Any]] = [
        ToolPermissionMiddleware(frozenset(get_settings().tools_requiring_approval))
    ]
    model, fallbacks = models.build_chain(chain)
    if fallbacks:
        middleware.append(TurnModelFallback(*fallbacks))
    return create_agent(
        model=model,
        tools=[*tools, *INTERACTION_TOOLS.values()],
        system_prompt=system_prompt(tool_names),
        context_schema=TurnContext,
        middleware=middleware,
    )


CHAT = AgentSpec(key="chat", version="chat-ai-v1", build=build)
