from datetime import datetime
from typing import Any

from langchain_core.tools import tool

from app.modules.ai.tools.results import day_label, local_zone


@tool(parse_docstring=True)
def get_current_time() -> dict[str, Any]:
    """Return the current date and time in the app's time zone.

    Use it when asked what time or date it is, and before working out a date
    the question gives in words ("hôm nay", "tuần sau", "tháng này").
    `now` is ISO 8601 with its offset; `day_label` names the day of the week
    and the date ("Thứ Sáu 06/11/2026").
    """
    now = datetime.now(local_zone()).replace(microsecond=0)
    return {"now": now.isoformat(), "day_label": day_label(now)}
