"""Who is calling: the HTTP side of authentication.

This adapter finds the token (header or cookie), applies the CSRF rule and hands
the token to `app.state.authenticate`. Checking the token belongs to the auth
module, which `main.py` binds to that port: infrastructure never imports a
business module.
"""

from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.errors import DomainError, fail
from app.common.principal import Principal
from app.infrastructure.database.session import SessionDep
from app.infrastructure.http.csrf import require_same_origin

#: Turns an access token into its user, or fails with 401.
type Authenticate = Callable[[AsyncSession, str], Awaitable[Principal]]

_bearer = HTTPBearer(auto_error=False)

#: The access token of a browser session (HttpOnly cookie). A client that is not
#: a browser sends the same token as `Authorization: Bearer` instead.
ACCESS_COOKIE = "access_token"

#: Methods that do not change state: a cookie needs no CSRF check on them.
_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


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
    session: AsyncSession, request: Request, token: str, *, from_cookie: bool
) -> Principal:
    if from_cookie and request.method not in _SAFE_METHODS:
        # A cookie is attached by the browser to a request any page can make.
        require_same_origin(request)
    authenticate: Authenticate = request.app.state.authenticate
    return await authenticate(session, token)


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
