from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.common.dependencies.csrf import require_same_origin
from app.common.exceptions.handlers import DomainError, fail
from app.config.security import decode_token
from app.database.session import SessionDep
from app.modules.auth.repository import AuthRepository

_bearer = HTTPBearer(auto_error=False)

#: The access token of a browser session (HttpOnly cookie). A client that is not
#: a browser sends the same token as `Authorization: Bearer` instead.
ACCESS_COOKIE = "access_token"

#: Methods that do not change state: a cookie needs no CSRF check on them.
_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


@dataclass(frozen=True)
class Principal:
    """The authenticated user of a request. Carries no workspace: that is
    resolved per request by the workspace dependency or from the resource."""

    id: UUID
    family_id: UUID
    name: str
    email: str
    is_superuser: bool


def _token(
    request: Request, credentials: HTTPAuthorizationCredentials | None
) -> tuple[str | None, bool]:
    """The access token of the request and whether it came from the cookie.

    The header wins when both are present: it is sent on purpose, while a cookie
    is attached by the browser whatever page made the request."""
    if credentials is not None:
        return credentials.credentials, False
    cookie = request.cookies.get(ACCESS_COOKIE)
    if cookie:
        return cookie, True
    return None, False


async def _authenticate(
    session: SessionDep, request: Request, token: str, *, from_cookie: bool
) -> Principal:
    if from_cookie and request.method not in _SAFE_METHODS:
        # A cookie is attached by the browser to a request any page can make.
        require_same_origin(request)
    user_id, family_id = decode_token(token)
    repository = AuthRepository(session)
    user = await repository.user_by_id(user_id=user_id)
    # Logging out revokes the family, so every access token of that session
    # stops working at once instead of living until it expires.
    if (
        user is None
        or not user["is_active"]
        or not await repository.session_is_alive(user_id=user_id, family_id=family_id)
    ):
        fail(401, "session_revoked")
    return Principal(
        id=user["id"],
        family_id=family_id,
        name=user["name"],
        email=user["email"],
        is_superuser=user["is_superuser"],
    )


async def current_user(
    request: Request,
    session: SessionDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Principal:
    token, from_cookie = _token(request, credentials)
    if token is None:
        fail(401, "authentication_required")
    return await _authenticate(session, request, token, from_cookie=from_cookie)


CurrentUser = Annotated[Principal, Depends(current_user)]


async def superuser(user: CurrentUser) -> Principal:
    """System administration (QD-34): superusers only, whatever their roles."""
    if not user.is_superuser:
        fail(403, "superuser_required")
    return user


SuperUser = Annotated[Principal, Depends(superuser)]


async def optional_user(
    request: Request,
    session: SessionDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> Principal | None:
    """The user when a token is sent, None for an anonymous visitor (public
    share links). A bearer token that is sent must still be valid. A cookie is
    different: the browser attaches it to every request, so one that has
    expired or been revoked means "not signed in", not an error."""
    token, from_cookie = _token(request, credentials)
    if token is None:
        return None
    if not from_cookie:
        return await _authenticate(session, request, token, from_cookie=False)
    try:
        return await _authenticate(session, request, token, from_cookie=True)
    except DomainError as error:
        if error.status == 401:
            return None
        raise


OptionalUser = Annotated[Principal | None, Depends(optional_user)]
