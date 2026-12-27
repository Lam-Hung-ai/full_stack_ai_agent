from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.common.schemas import EmailInput, Name, Password, TokenInput
from app.modules.workspaces.schemas import WorkspaceResponse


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
