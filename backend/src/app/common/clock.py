"""The current time, in one place so every module stores the same form."""

from datetime import UTC, datetime


def now() -> datetime:
    return datetime.now(UTC)
