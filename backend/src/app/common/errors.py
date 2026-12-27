"""Business errors, free of any transport. Services raise `DomainError`
(through `fail`); `infrastructure/http/error_handlers.py` maps it to HTTP."""

from collections.abc import Mapping
from typing import NoReturn


class DomainError(Exception):
    def __init__(
        self,
        status: int,
        code: str,
        message: str | None = None,
        details: dict | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(code)
        self.status = status
        self.code = code
        self.message = message
        #: Safe data that helps the frontend react; never internals.
        self.details = details
        #: Response headers such as `Retry-After`.
        self.headers = headers


def fail(
    status: int,
    code: str,
    message: str | None = None,
    details: dict | None = None,
    *,
    headers: Mapping[str, str] | None = None,
) -> NoReturn:
    raise DomainError(status, code, message, details, headers)
