"""Chat models the agents run on.

Models are configured only in the database (`/admin/llm`, QD-34, QD-37): each
purpose (`chat`, `title`) lists its models in order, built by
`init_chat_model` (`llm.catalog.init_model`). A purpose with no model cannot
run, except with AGENT_FAKE_MODEL (load tests). Agents call these through the
module (`models.build_chain(...)`), so tests replace them with scripted fakes.
"""

from typing import Any

from langchain_core.language_models import BaseChatModel, LanguageModelInput
from langchain_core.messages import BaseMessage
from langchain_core.runnables import Runnable

from app.config.settings import get_settings
from app.modules.llm import catalog
from app.modules.llm.catalog import ModelChain, ModelSpec

#: A model may reason before it names the chat; 40 tokens (enough for the
#: name itself) would all go to the reasoning.
TITLE_MAX_TOKENS = 512


class ModelNotConfigured(Exception):
    """No model is assigned to the purpose in `/admin/llm`."""


def ready(chain: ModelChain | None) -> bool:
    """Whether a turn can run on `chain` (a turn checks before saving)."""
    return chain is not None or get_settings().agent_fake_model


def from_spec(spec: ModelSpec, **overrides: Any) -> BaseChatModel:
    """A model configured in the database."""
    return catalog.build(spec, **overrides)


def build_chain(chain: ModelChain | None) -> tuple[BaseChatModel, list[BaseChatModel]]:
    """The model answering a turn and its fallbacks, in order."""
    if get_settings().agent_fake_model:
        from app.modules.ai.models.fake import LoadTestModel

        return LoadTestModel(), []
    if chain is None:
        raise ModelNotConfigured("chat")
    built = [from_spec(spec, streaming=True) for spec in chain.specs]
    return built[0], built[1:]


def build_title_model(
    chain: ModelChain | None = None,
) -> Runnable[LanguageModelInput, BaseMessage]:
    """A short, non-streaming call that names a new chat (C01): the models of
    the `title` purpose in order (the next one when a call fails)."""
    if get_settings().agent_fake_model:
        from app.modules.ai.models.fake import LoadTestModel

        return LoadTestModel(words=4, word_delay=0)
    if chain is None:
        raise ModelNotConfigured("title")
    first, *rest = [
        from_spec(spec, streaming=False, max_tokens=TITLE_MAX_TOKENS)
        for spec in chain.specs
    ]
    return first.with_fallbacks(rest) if rest else first
