"""Stands in for orjson, whose every release up to 3.13.0 has unfixed bugs:
GHSA-x24x-6cph-g679 (critical), GHSA-gxwc-9pfr-x84p, GHSA-8w9h-qcf8-jg86 and
GHSA-xx49-6mph-j9xm.

`langgraph_sdk` imports orjson as soon as LangGraph loads, but only its client
for a remote LangGraph server calls it, and this app has none. `langsmith`
uses `json` when the names are missing. Anything else fails here, loudly.

Once a fixed release is out and something needs it: delete this folder and the
lines naming it in `backend/pyproject.toml`, then run `uv lock`.
"""

from typing import NoReturn


def __getattr__(name: str) -> NoReturn:
    raise AttributeError(
        f"orjson.{name} is not available: orjson was removed for its unfixed "
        "memory bugs, see backend/stubs/no-orjson"
    )
