"""Langfuse traces of assistant turns (S9): model calls, tools, tokens and
cost per turn. Off unless `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY`
are set; then each turn's run carries a LangChain callback handler.

With LANGFUSE_MASK_CONTENT (the default) every input, output and metadata
payload is masked before it leaves the process: the trace keeps model, token
usage, latency and status. Turn it off only for a Langfuse instance allowed to
store chat content.
"""

import logging
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from langchain_core.runnables import RunnableConfig

from app.config.settings import get_settings

logger = logging.getLogger(__name__)

#: What Langfuse receives in place of any prompt, answer or tool payload.
MASKED = "[ẩn]"


@dataclass(frozen=True)
class TurnTrace:
    """The ids a turn's trace and log lines carry."""

    assistant_id: str
    conversation_id: str
    workspace_id: str
    user_id: str


def mask_content(*, data: Any, **_: Any) -> Any:
    """Langfuse `mask` hook: drop the content, keep that there was some."""
    return None if data is None else MASKED


@lru_cache(maxsize=1)
def _client() -> Any | None:
    settings = get_settings()
    if not settings.langfuse_public_key or not settings.langfuse_secret_key:
        return None
    from langfuse import Langfuse

    return Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key.get_secret_value(),
        host=settings.langfuse_host,
        mask=mask_content if settings.langfuse_mask_content else None,
    )


def tracing_config(trace: TurnTrace) -> RunnableConfig | None:
    """Run config tracing one turn, or None when tracing is off. The
    conversation is the Langfuse session and the user its user."""
    if _client() is None:
        return None
    from langfuse.langchain import CallbackHandler

    return {
        "callbacks": [CallbackHandler(public_key=get_settings().langfuse_public_key)],
        "run_name": "chat-turn",
        "metadata": {
            "langfuse_session_id": trace.conversation_id,
            "langfuse_user_id": trace.user_id,
            "langfuse_tags": ["chat"],
            "assistant_id": trace.assistant_id,
            "workspace_id": trace.workspace_id,
        },
    }


def flush_traces() -> None:
    """Send what is buffered; called when the app shuts down."""
    client = _client()
    if client is not None:
        try:
            client.shutdown()
        except Exception:
            logger.warning("chat.langfuse_flush_failed", exc_info=True)
