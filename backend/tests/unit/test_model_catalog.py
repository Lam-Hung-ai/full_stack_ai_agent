"""How a model of `/admin/llm` reaches `init_chat_model` (QD-37)."""

import pytest

from app.modules.llm import catalog


@pytest.fixture
def calls(monkeypatch):
    seen: list[tuple[str, dict]] = []

    def init_chat_model(model, *, model_provider, **kwargs):
        seen.append((model_provider, kwargs))
        return object()

    monkeypatch.setattr(catalog, "init_chat_model", init_chat_model)
    return seen


def test_timeout_is_seconds_everywhere_and_milliseconds_for_openrouter(calls):
    catalog.init_model("m", "openai")
    catalog.init_model("m", "openrouter")
    catalog.init_model("m", "openrouter", timeout=2.5)

    (_, openai), (_, openrouter), (_, own) = calls
    assert openai["timeout"] == 30.0
    assert openrouter["timeout"] == 30_000
    assert own["timeout"] == 2_500


def test_no_retries_inside_the_client_unless_the_model_says_so(calls):
    catalog.init_model("m", "openai")
    catalog.init_model("m", "openai", max_retries=2, request_timeout=5)

    (_, default), (_, own) = calls
    assert default["max_retries"] == 0
    assert own == {"timeout": 5.0, "max_retries": 2}
