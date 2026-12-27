"""The turn's models in order, the next one when a call fails.

Unlike LangChain's `ModelFallbackMiddleware`, a model that failed is not
tried again in the same turn: a turn calls the model again after each tool
call, and a model that is down would otherwise cost its timeout every time.
"""

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from langchain.agents.middleware import AgentMiddleware
from langchain.agents.middleware.types import ModelRequest, ModelResponse
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langgraph.errors import GraphBubbleUp

from app.modules.ai.tools.context import TurnContext

logger = logging.getLogger(__name__)


class TurnModelFallback(AgentMiddleware):
    def __init__(self, *fallbacks: BaseChatModel) -> None:
        super().__init__()
        self.fallbacks = fallbacks

    async def awrap_model_call(
        self,
        request: ModelRequest[Any],
        handler: Callable[[ModelRequest[Any]], Awaitable[ModelResponse[Any]]],
    ) -> ModelResponse[Any] | AIMessage:
        context = request.runtime.context if request.runtime else None
        failed = context.failed_models if isinstance(context, TurnContext) else set()
        chain = [request.model, *self.fallbacks]
        error: Exception | None = None
        for position, model in enumerate(chain):
            # The last model is always tried: a turn never ends without a call.
            if position in failed and position < len(chain) - 1:
                continue
            try:
                return await handler(request.override(model=model))
            except GraphBubbleUp:
                raise
            except Exception as exc:  # noqa: BLE001 -- any provider error tries the next model
                failed.add(position)
                error = exc
                logger.warning(
                    "chat.model_failed",
                    extra={
                        "fields": {"position": position, "reason": type(exc).__name__}
                    },
                )
        assert error is not None
        raise error
