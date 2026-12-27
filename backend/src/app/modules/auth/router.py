from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response, status

from app.config.settings import get_settings
from app.infrastructure.database.session import SessionDep
from app.infrastructure.email import MailerDep, deliver
from app.infrastructure.http.authentication import (
    ACCESS_COOKIE,
    CurrentUser,
    OptionalUser,
)
from app.infrastructure.http.csrf import require_same_origin
from app.infrastructure.http.rate_limit import rate_limit
from app.modules.auth import schemas
from app.modules.auth.service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])
users_router = APIRouter(prefix="/users", tags=["Users"])

#: Passwords, accounts and mail: tight, against guessing and flooding.
#: Session reads and refreshes per IP and minute; several tabs and users
#: behind one NAT share it.
SESSION_RATE_LIMIT = 300

GUARDED = [Depends(rate_limit("auth", lambda: get_settings().auth_rate_limit))]
#: Every page load refreshes or reads the session: a separate, wider bucket.
SESSION = [Depends(rate_limit("session", SESSION_RATE_LIMIT))]

REFRESH_COOKIE = "refresh_token"
REMEMBER_COOKIE = "remember_login"
COOKIE_PATH = "/api/v1/auth"

#: A browser page sends `X-Session-Mode: cookie`. The access token then lives in
#: an HttpOnly cookie and is left out of the JSON, so the page's JavaScript never
#: sees it. Any other client gets the token in the body as before.
SESSION_MODE_HEADER = "x-session-mode"


def _cookie_mode(request: Request) -> bool:
    return request.headers.get(SESSION_MODE_HEADER, "").lower() == "cookie"


def _set_session_cookies(response: Response, raw: str, *, persistent: bool) -> None:
    settings = get_settings()
    # A session cookie unless the user asked to be remembered.
    max_age = settings.refresh_token_days * 86400 if persistent else None
    for name, value in ((REFRESH_COOKIE, raw), (REMEMBER_COOKIE, str(int(persistent)))):
        response.set_cookie(
            name,
            value,
            max_age=max_age,
            path=COOKIE_PATH,
            secure=settings.cookie_secure,
            httponly=True,
            samesite="strict",
        )
    response.headers["Cache-Control"] = "no-store"


def _access_cookie_attributes() -> dict:
    return {
        "path": "/",
        "secure": get_settings().cookie_secure,
        "httponly": True,
        # Lax, not Strict: a link in a letter (invitation, shared chat) must
        # arrive with the session. State-changing requests are checked apart
        # (infrastructure/http/csrf.py).
        "samesite": "lax",
    }


def _open_session(
    request: Request,
    response: Response,
    body: schemas.TokenResponse,
    raw: str,
    *,
    persistent: bool,
) -> None:
    """Set the refresh cookie and, for a browser, the access cookie."""
    _set_session_cookies(response, raw, persistent=persistent)
    token = body.access_token
    if token and _cookie_mode(request):
        # As long as the session, not as long as the token: the page's server
        # render then knows a session exists even when the token has expired,
        # and the browser refreshes it. The backend rejects an expired token.
        max_age = get_settings().refresh_token_days * 86400 if persistent else None
        response.set_cookie(
            ACCESS_COOKIE, token, max_age=max_age, **_access_cookie_attributes()
        )
        body.access_token = None


def _clear_session_cookies(response: Response) -> None:
    response.delete_cookie(REFRESH_COOKIE, path=COOKIE_PATH)
    response.delete_cookie(REMEMBER_COOKIE, path=COOKIE_PATH)
    response.delete_cookie(ACCESS_COOKIE, **_access_cookie_attributes())


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=schemas.UserResponse,
    dependencies=GUARDED,
)
async def register(
    data: schemas.Register,
    session: SessionDep,
    mailer: MailerDep,
    background: BackgroundTasks,
) -> schemas.UserResponse:
    user, letter = await AuthService(session).register(data)
    background.add_task(deliver, mailer, letter)
    return user


@router.post("/login", response_model=schemas.TokenResponse, dependencies=GUARDED)
async def login(
    data: schemas.Login, request: Request, session: SessionDep, response: Response
) -> schemas.TokenResponse:
    body, raw = await AuthService(session).login(data)
    _open_session(request, response, body, raw, persistent=data.remember)
    return body


@router.post("/refresh", response_model=schemas.TokenResponse, dependencies=SESSION)
async def refresh(
    request: Request, response: Response, session: SessionDep
) -> schemas.TokenResponse:
    require_same_origin(request)
    body, raw = await AuthService(session).refresh(request.cookies.get(REFRESH_COOKIE))
    _open_session(
        request,
        response,
        body,
        raw,
        persistent=request.cookies.get(REMEMBER_COOKIE) == "1",
    )
    return body


@router.post("/session", response_model=schemas.SessionResponse, dependencies=SESSION)
async def start_session(
    request: Request, response: Response, session: SessionDep
) -> schemas.SessionResponse:
    """Refresh + profile + workspaces in one round trip, used on page load."""
    require_same_origin(request)
    body, raw = await AuthService(session).session(request.cookies.get(REFRESH_COOKIE))
    _open_session(
        request,
        response,
        body,
        raw,
        persistent=request.cookies.get(REMEMBER_COOKIE) == "1",
    )
    return body


async def _end_session(
    request: Request,
    user: OptionalUser,
    session: SessionDep,
    response: Response,
    *,
    all_sessions: bool,
) -> None:
    # Without a bearer header, cookies say who is signing out: only our own
    # pages may do that.
    if "authorization" not in request.headers:
        require_same_origin(request)
    service = AuthService(session)
    if user is not None:
        await service.logout(
            user_id=user.id, family_id=user.family_id, all_sessions=all_sessions
        )
    else:
        # The access token is missing or has expired, which is the usual reason
        # to sign out: the refresh cookie still names the session.
        await service.logout_by_refresh_token(
            request.cookies.get(REFRESH_COOKIE), all_sessions=all_sessions
        )
    _clear_session_cookies(response)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, dependencies=SESSION)
async def logout(
    request: Request, user: OptionalUser, session: SessionDep, response: Response
) -> None:
    await _end_session(request, user, session, response, all_sessions=False)


@router.post(
    "/logout-all", status_code=status.HTTP_204_NO_CONTENT, dependencies=SESSION
)
async def logout_all(
    request: Request, user: OptionalUser, session: SessionDep, response: Response
) -> None:
    await _end_session(request, user, session, response, all_sessions=True)


@router.post(
    "/email-verification/request",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=GUARDED,
)
async def request_email_verification(
    data: schemas.EmailInput,
    session: SessionDep,
    mailer: MailerDep,
    background: BackgroundTasks,
) -> None:
    """Same answer whether or not the email has an unverified account."""
    letter = await AuthService(session).request_link(
        email=data.email, purpose="email_verify"
    )
    if letter:
        background.add_task(deliver, mailer, letter)


@router.post(
    "/email-verification/confirm",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=GUARDED,
)
async def confirm_email(data: schemas.TokenInput, session: SessionDep) -> None:
    await AuthService(session).confirm_email(data.token)


@router.post(
    "/password-reset/request",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=GUARDED,
)
async def request_password_reset(
    data: schemas.EmailInput,
    session: SessionDep,
    mailer: MailerDep,
    background: BackgroundTasks,
) -> None:
    """Same answer whether or not the email has an account."""
    letter = await AuthService(session).request_link(
        email=data.email, purpose="password_reset"
    )
    if letter:
        background.add_task(deliver, mailer, letter)


@router.post(
    "/password-reset/confirm",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=GUARDED,
)
async def confirm_password_reset(
    data: schemas.PasswordReset, session: SessionDep
) -> None:
    await AuthService(session).reset_password(data)


@users_router.get("/me", response_model=schemas.UserResponse)
async def me(user: CurrentUser, session: SessionDep) -> schemas.UserResponse:
    return await AuthService(session).profile(user_id=user.id)
