from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from app.common.schemas import EmailInput, Name, TokenInput
from app.modules.workspaces.schemas import WorkspaceResponse


def _password_complexity(value: str) -> str:
    has_mixed_case = any(c.islower() for c in value) and any(c.isupper() for c in value)
    has_number = any(c.isdigit() for c in value)
    has_special = any(not c.isalnum() for c in value)
    if not (has_mixed_case and has_number and has_special):
        raise ValueError(
            "Password must include uppercase, lowercase, number and special character"
        )
    return value


Password = Annotated[
    str,
    StringConstraints(min_length=8, max_length=256),
    AfterValidator(_password_complexity),
]


class Register(EmailInput):
    name: Name
    password: Password


class Login(EmailInput):
    password: str = Field(min_length=1, max_length=256)
    #: Keep the refresh cookie after the browser closes.
    remember: bool = False


class PasswordReset(TokenInput):
    password: Password


class UserResponse(BaseModel):
    id: UUID
    name: str
    email: str
    email_verified: bool
    #: Shows the system administration pages (QD-34).
    is_superuser: bool
    avatar_url: str | None
    created_at: datetime


class TokenResponse(BaseModel):
    #: Absent in a browser session (`X-Session-Mode: cookie`): the token is then
    #: only in an HttpOnly cookie and never reaches the page's JavaScript.
    access_token: str | None = None
    token_type: str = "bearer"  # noqa: S105 -- a scheme, not a secret
    expires_in: int


class SessionResponse(TokenResponse):
    """Everything the frontend needs to open a session, in one round trip."""

    user: UserResponse
    workspaces: list[WorkspaceResponse]
