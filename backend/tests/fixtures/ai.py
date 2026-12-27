"""A scripted chat model in place of the models of `/admin/llm`."""

import json
import re
import time
from collections.abc import Callable, Iterator, Sequence
from typing import Any

import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGenerationChunk


class ScriptedModel(GenericFakeChatModel):
    """Streams the scripted replies word by word and records every prompt
    and every tool list the ai binds."""

    prompts: list[list[BaseMessage]] = []
    bound_tools: list[list[str]] = []
    fail_after_words: int | None = None
    #: Seconds per streamed token, to keep a turn running for a while.
    word_delay: float = 0
    streamed_words: int = 0
    #: Runs before each reply, e.g. to change grants in the middle of a turn.
    before_reply: Callable[[], None] | None = None

    def bind_tools(self, tools: Any, **kwargs: Any) -> ScriptedModel:
        self.bound_tools.append(sorted(getattr(item, "name", item) for item in tools))
        return self

    def _stream(
        self, messages: list[BaseMessage], *args: Any, **kwargs: Any
    ) -> Iterator[ChatGenerationChunk]:
        self.prompts.append(list(messages))
        if self.before_reply is not None:
            self.before_reply()
        reply = self._generate(messages).generations[0].message
        if isinstance(reply, AIMessage) and reply.tool_calls:
            yield ChatGenerationChunk(
                message=AIMessageChunk(
                    content="",
                    tool_call_chunks=[
                        {
                            "name": call["name"],
                            "args": json.dumps(call["args"]),
                            "id": call["id"],
                            "index": index,
                        }
                        for index, call in enumerate(reply.tool_calls)
                    ],
                )
            )
            return
        for index, token in enumerate(re.split(r"(\s)", str(reply.content))):
            if self.fail_after_words is not None and index >= self.fail_after_words:
                raise RuntimeError("provider exploded")
            if self.word_delay:
                time.sleep(self.word_delay)
            self.streamed_words += 1
            yield ChatGenerationChunk(message=AIMessageChunk(content=token))


def scripted(
    *replies: str | AIMessage,
    fail_after_words: int | None = None,
    word_delay: float = 0,
    before_reply: Callable[[], None] | None = None,
) -> ScriptedModel:
    return ScriptedModel(
        messages=iter(
            [r if isinstance(r, AIMessage) else AIMessage(content=r) for r in replies]
        ),
        prompts=[],
        bound_tools=[],
        fail_after_words=fail_after_words,
        word_delay=word_delay,
        before_reply=before_reply,
    )


@pytest.fixture
def scripted_model(monkeypatch):
    """Replace the model; call with the replies the ai should give.
    `fallbacks` are the next models of the chain, tried in order. A turn uses
    these when no chat model is assigned in the database; tests that assign
    one (`db_models`) still run on it."""
    from app.modules.ai.agents import registry as agents
    from app.modules.ai.models import factory as models
    from app.modules.conversations import turns

    real_build_chain = models.build_chain

    def install(
        *replies: str | AIMessage,
        fail_after_words: int | None = None,
        word_delay: float = 0,
        before_reply: Callable[[], None] | None = None,
        fallbacks: Sequence[ScriptedModel] = (),
    ) -> ScriptedModel:
        model = scripted(
            *replies,
            fail_after_words=fail_after_words,
            word_delay=word_delay,
            before_reply=before_reply,
        )

        def build_chain(chain):
            if chain is not None:  # assigned in the database (`db_models`)
                return real_build_chain(chain)
            return model, list(fallbacks)

        monkeypatch.setattr(models, "build_chain", build_chain)
        monkeypatch.setattr(turns, "ready", lambda chain: True)
        agents.get_agent.cache_clear()
        return model

    yield install
    agents.get_agent.cache_clear()


@pytest.fixture(autouse=True)
def title_model(request, monkeypatch):
    """Naming a chat (C01) never reaches a provider in tests. By default no
    title model is configured, so the first-line name stays; call with a
    reply to name it."""
    if "pg" not in request.fixturenames:
        return None  # no app here: unit tests
    # The app may be imported only once the test database exists.
    request.getfixturevalue("pg")
    from app.modules.ai.models import factory as models
    from app.modules.conversations import titles

    real = models.build_title_model

    def unavailable(chain=None):
        if chain is not None:  # models from the database (tests replace those)
            return real(chain)
        raise models.ModelNotConfigured("title")

    monkeypatch.setattr(titles, "build_title_model", unavailable)

    def install(reply: str) -> GenericFakeChatModel:
        model = GenericFakeChatModel(messages=iter([AIMessage(content=reply)]))
        monkeypatch.setattr(titles, "build_title_model", lambda chain=None: model)
        return model

    return install
