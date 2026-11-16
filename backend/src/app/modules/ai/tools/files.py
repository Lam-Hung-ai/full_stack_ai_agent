import json
import logging
from typing import Literal

from langchain.tools import ToolRuntime
from langchain_core.messages import ToolMessage
from langchain_core.tools import tool

from app.modules.ai.tools.context import TurnContext

logger = logging.getLogger(__name__)


@tool(parse_docstring=True)
async def create_file(
    name: str,
    format: Literal["csv", "md", "txt", "xlsx"],
    runtime: ToolRuntime[TurnContext],
    content: str | None = None,
    rows: list[list[str | int | float | None]] | None = None,
) -> str | ToolMessage:
    """Create a file the user can download, attached to your answer.

    Use it when the user asks for a document or spreadsheet to keep, e.g.
    "lập bảng Excel", "xuất CSV", "viết thành file Markdown". In your answer
    name the file instead of repeating all of its content. The file shows as a
    download card under your answer: never write a link or a path to it.

    Args:
        name: what a person would call the file, in the user's language with its
            accents and spaces, saying what it holds, e.g. "Bảng chi phí tháng
            10-2026" (no underscores, no extension needed).
        format: csv or xlsx for a table, md or txt for text.
        content: the whole text, for md and txt.
        rows: for csv and xlsx, a list of rows (each a list of cells); the first
            row holds the headers.
    """
    sink = runtime.context.file_sink if runtime.context else None
    if sink is None:
        return _failed(runtime, "Lúc này không tạo được tệp.")
    try:
        result = await sink(name, format, content, rows)
    except ValueError as error:
        return _failed(runtime, f"Không tạo được tệp: {error}")
    except Exception:
        logger.warning("chat.create_file_failed", exc_info=True)
        return _failed(runtime, "Không lưu được tệp lúc này. Thử lại sau.")
    return json.dumps(result, ensure_ascii=False)


def _failed(runtime: ToolRuntime[TurnContext], text: str) -> ToolMessage:
    """A failed call: the error status reaches the model and, as AG-UI's
    `error`, the saved answer, so the UI can flag the step (a plain string
    would read as success)."""
    return ToolMessage(
        content=text,
        tool_call_id=runtime.tool_call_id or "",
        name="create_file",
        status="error",
    )
