"""What a tool hands the model, and how it refuses (QD-38).

A result carries what the model needs and no more: at most `LIMIT` rows, the
`total` so the model knows how many there are, and a `url` to the screen that
shows everything when there is one. Values are made JSON-ready here: LangChain
stores a tool's dict result as JSON and falls back to `str()` (a Python repr)
when a value is not serializable. Refusals are Vietnamese: the model passes
them on to the user nearly word for word.
"""

import unicodedata
from collections.abc import Mapping, Sequence
from datetime import date, datetime, tzinfo
from decimal import Decimal
from functools import cache
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from app.common.exceptions.handlers import DomainError
from app.config.settings import get_settings

#: Rows in one result; the model reads the rest on the screen behind `url`.
LIMIT = 20

#: Days of the week, Monday first (`date.weekday()`).
WEEKDAYS = ("Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ nhật")

#: What the user hears when a service refuses (keyed by HTTP status).
DOMAIN_ERRORS = {
    403: "Bạn không có quyền xem dữ liệu này.",
    404: "Không tìm thấy dữ liệu này, hoặc bạn không có quyền xem.",
    409: "Dữ liệu đang ở trạng thái không cho phép việc này.",
    422: "Tham số không hợp lệ.",
}
UNAVAILABLE = "Không lấy được dữ liệu lúc này. Thử lại sau."


class ToolError(Exception):
    """A refusal or failure to tell the user; the text is Vietnamese.
    `permissions.ToolPermissionMiddleware` turns it into an error result."""


def tool_error(error: DomainError) -> ToolError:
    """A service's `DomainError` as the user should hear it."""
    return ToolError(DOMAIN_ERRORS.get(error.status, UNAVAILABLE))


@cache
def local_zone() -> tzinfo:
    """The time zone of every date a tool shows (APP_TIMEZONE)."""
    return ZoneInfo(get_settings().app_timezone)


def uuid_arg(value: str, what: str) -> UUID:
    """An id the model passed, or a refusal it can act on. Tools take ids as
    text so a wrong one gets this message, not a schema error."""
    try:
        return UUID(value.strip())
    except (AttributeError, ValueError):
        raise ToolError(
            f"{what} không hợp lệ: cần id lấy từ kết quả tra cứu."
        ) from None


def optional_uuid_arg(value: str | None, what: str) -> UUID | None:
    return uuid_arg(value, what) if value and value.strip() else None


def plain(value: Any) -> Any:
    """`value` as JSON can hold it; times in the local time zone."""
    if value is None or isinstance(value, bool | int | float | str):
        return value
    if isinstance(value, datetime):
        return (value.astimezone(local_zone()) if value.tzinfo else value).isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, Mapping):
        return {str(key): plain(item) for key, item in value.items()}
    if isinstance(value, list | tuple | set | frozenset):
        return [plain(item) for item in value]
    if isinstance(value, UUID):
        return str(value)
    return str(value)


def pick(row: Mapping[str, Any], fields: Sequence[str]) -> dict[str, Any]:
    """Only the allowed `fields` of a row, in that order, JSON-ready."""
    return {field: plain(row[field]) for field in fields if field in row}


def listing(
    items: list[dict[str, Any]], total: int, url: str | None = None
) -> dict[str, Any]:
    shown = items[:LIMIT]
    return {"items": plain(shown), "total": total, "shown": len(shown), "url": url}


def single(item: dict[str, Any], url: str | None = None) -> dict[str, Any]:
    return {"item": plain(item), "url": url}


def day_label(value: date | datetime) -> str:
    """ "Thứ Sáu 06/11/2026" in the local time zone. Results carry it next to
    the ISO value because a model miscounts the day of the week of a date."""
    if isinstance(value, datetime):
        value = (value.astimezone(local_zone()) if value.tzinfo else value).date()
    return f"{WEEKDAYS[value.weekday()]} {value:%d/%m/%Y}"


def fold(text: str) -> str:
    """Lower case without accents, for matching typed names."""
    text = text.replace("đ", "d").replace("Đ", "D")
    return "".join(
        char
        for char in unicodedata.normalize("NFD", text)
        if not unicodedata.combining(char)
    ).casefold()
