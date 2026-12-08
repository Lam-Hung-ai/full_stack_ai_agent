"""Browser sessions: the access token in an HttpOnly cookie (G3 of
docs/frontend-session-cookie-plan.md).

A page sends `X-Session-Mode: cookie`; every other client keeps the bearer
token. The cookie is attached by the browser to any request, so requests that
change data are checked for their origin, and a stale cookie on a public
endpoint means "not signed in".
"""

from datetime import timedelta

import jwt
import pytest

from app.config.security import now
from app.config.settings import get_settings
from tests.fixtures.auth import PASSWORD

AUTH = "/api/v1/auth"
COOKIE_MODE = {"X-Session-Mode": "cookie"}
OUR_PAGE = {"Origin": "http://localhost:3000"}


def set_cookies(response) -> dict[str, str]:
    """Each Set-Cookie header of the response, by cookie name."""
    return {
        header.split("=", 1)[0]: header
        for header in response.headers.get_list("set-cookie")
    }


async def sign_in(client, user, *, remember: bool = False):
    response = await client.post(
        f"{AUTH}/login",
        json={"email": user.email, "password": PASSWORD, "remember": remember},
        headers=COOKIE_MODE,
    )
    assert response.status_code == 200, response.text
    return response


def expired_token(user_id, family_id) -> str:
    """A well-formed access token that ran out a minute ago."""
    settings = get_settings()
    issued = now() - timedelta(minutes=settings.access_token_minutes + 1)
    return jwt.encode(
        {
            "sub": str(user_id),
            "sid": str(family_id),
            "iss": settings.jwt_issuer,
            "aud": settings.jwt_audience,
            "iat": issued,
            "exp": issued + timedelta(minutes=settings.access_token_minutes),
            "type": "access",
        },
        settings.jwt_secret.get_secret_value(),
        algorithm="HS256",
    )


def use_cookie(client, name: str, value: str, path: str = "/") -> None:
    """Replace the cookie the browser holds (httpx files it under `test.local`)."""
    client.cookies.delete(name)
    client.cookies.set(name, value, domain="test.local", path=path)


# --- what a browser login returns ------------------------------------------


async def test_a_browser_login_keeps_the_token_out_of_the_json(client, make_user):
    response = await sign_in(client, make_user("an@example.com"))

    assert response.json()["access_token"] is None
    cookies = set_cookies(response)
    access = cookies["access_token"]
    assert "HttpOnly" in access
    assert "SameSite=lax" in access
    assert "Path=/;" in access + ";"
    assert response.headers["Cache-Control"] == "no-store"
    # The refresh cookie keeps its narrow path and strict mode.
    assert "Path=/api/v1/auth" in cookies["refresh_token"]
    assert "SameSite=strict" in cookies["refresh_token"]


async def test_other_clients_keep_the_token_in_the_body(client, make_user):
    user = make_user("an@example.com")
    response = await client.post(
        f"{AUTH}/login", json={"email": user.email, "password": PASSWORD}
    )

    assert isinstance(response.json()["access_token"], str)
    assert "access_token" not in set_cookies(response)


async def test_the_access_cookie_lasts_as_long_as_the_session(client, make_user):
    user = make_user("an@example.com")

    session_only = set_cookies(await sign_in(client, user, remember=False))[
        "access_token"
    ]
    remembered = set_cookies(await sign_in(client, user, remember=True))["access_token"]

    assert "Max-Age" not in session_only
    days = get_settings().refresh_token_days
    assert f"Max-Age={days * 86400}" in remembered


async def test_refresh_and_session_do_the_same_in_a_browser(client, make_user):
    await sign_in(client, make_user("an@example.com"))

    for endpoint in ("refresh", "session"):
        response = await client.post(f"{AUTH}/{endpoint}", headers=COOKIE_MODE)
        assert response.status_code == 200, response.text
        assert response.json()["access_token"] is None
        assert "access_token" in set_cookies(response)


# --- the cookie authenticates ------------------------------------------------


async def test_the_access_cookie_authenticates_requests(client, make_user):
    user = make_user("an@example.com")
    await sign_in(client, user)

    me = await client.get("/api/v1/users/me")

    assert me.status_code == 200
    assert me.json()["email"] == "an@example.com"


async def test_a_bearer_header_wins_over_a_cookie(client, make_user, login):
    make_user("an@example.com")
    other = make_user("binh@example.com")
    await sign_in(client, make_user("cuong@example.com"))
    client.cookies.clear()
    await sign_in(client, make_user("dung@example.com"))

    bearer = await login(other)
    me = await client.get("/api/v1/users/me", headers=bearer)

    assert me.json()["email"] == "binh@example.com"


async def test_an_expired_cookie_is_refused_on_a_protected_route(client, make_user, db):
    user = make_user("an@example.com")
    await sign_in(client, user)
    (family,) = db("SELECT family_id FROM chat_app.refresh_tokens LIMIT 1")
    use_cookie(client, "access_token", expired_token(user.id, family["family_id"]))

    response = await client.get("/api/v1/users/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_access_token"


# --- a stale cookie on a public endpoint ----------------------------------------


async def test_a_stale_cookie_means_not_signed_in_on_a_public_endpoint(
    client, make_user, db
):
    user = make_user("an@example.com")
    await sign_in(client, user)
    (family,) = db("SELECT family_id FROM chat_app.refresh_tokens LIMIT 1")

    for stale in ("junk", expired_token(user.id, family["family_id"])):
        use_cookie(client, "access_token", stale)
        response = await client.get("/api/v1/shares/no-such-link")
        # Reached the lookup as a visitor; not rejected for the cookie.
        assert response.status_code == 404, response.text
        assert response.json()["error"]["code"] != "invalid_access_token"


async def test_a_bad_bearer_token_is_still_an_error_on_a_public_endpoint(client):
    response = await client.get(
        "/api/v1/shares/no-such-link", headers={"Authorization": "Bearer junk"}
    )

    assert response.status_code == 401


# --- requests that change data -----------------------------------------------------


@pytest.mark.parametrize(
    ("headers", "allowed"),
    [
        (OUR_PAGE, True),
        ({"Origin": "https://evil.example"}, False),
        ({"Origin": "http://localhost:3000", "Sec-Fetch-Site": "same-site"}, False),
        ({"Origin": "http://localhost:3000", "Sec-Fetch-Site": "cross-site"}, False),
        ({"Origin": "null"}, False),
        ({}, False),
    ],
)
async def test_a_cookie_request_that_changes_data_must_come_from_our_page(
    client, make_user, headers, allowed
):
    user = make_user("an@example.com")
    await sign_in(client, user)
    client.headers.pop("Origin", None)

    response = await client.post(
        f"/api/v1/workspaces/{user.personal_workspace_id}/folders",
        json={"name": "Việc"},
        headers=headers,
    )

    if allowed:
        assert response.status_code == 201, response.text
    else:
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "untrusted_origin"


async def test_reading_with_a_cookie_needs_no_origin_check(client, make_user):
    await sign_in(client, make_user("an@example.com"))

    response = await client.get(
        "/api/v1/users/me", headers={"Origin": "https://evil.example"}
    )

    assert response.status_code == 200


async def test_a_bearer_request_is_not_subject_to_the_origin_check(
    client, make_user, login
):
    user = make_user("an@example.com")
    headers = await login(user)
    client.headers.pop("Origin", None)

    response = await client.post(
        f"/api/v1/workspaces/{user.personal_workspace_id}/folders",
        json={"name": "Việc"},
        headers=headers,
    )

    assert response.status_code == 201, response.text


# --- logout -----------------------------------------------------------------------


async def test_logout_clears_every_cookie_of_the_session(client, make_user):
    await sign_in(client, make_user("an@example.com"))

    response = await client.post(f"{AUTH}/logout")

    assert response.status_code == 204
    cookies = set_cookies(response)
    assert set(cookies) == {"access_token", "refresh_token", "remember_login"}
    assert all("Max-Age=0" in header for header in cookies.values())
    assert (await client.get("/api/v1/users/me")).status_code == 401


async def test_logout_works_when_the_access_token_has_expired(client, make_user, db):
    user = make_user("an@example.com")
    await sign_in(client, user)
    (token,) = db("SELECT family_id FROM chat_app.refresh_tokens LIMIT 1")
    refresh = client.cookies.get("refresh_token", path="/api/v1/auth")
    use_cookie(client, "access_token", expired_token(user.id, token["family_id"]))

    response = await client.post(f"{AUTH}/logout")

    assert response.status_code == 204
    # The session is really over, not only forgotten by the browser.
    replay = await client.post(
        f"{AUTH}/refresh", headers={"Cookie": f"refresh_token={refresh}"}
    )
    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "invalid_refresh_token"


async def test_logout_all_by_refresh_cookie_ends_the_other_sessions_too(
    client, make_user, login, db
):
    user = make_user("an@example.com")
    phone = await login(user)
    await sign_in(client, user)
    (family,) = db(
        "SELECT family_id FROM chat_app.refresh_tokens ORDER BY created_at DESC LIMIT 1"
    )
    use_cookie(client, "access_token", expired_token(user.id, family["family_id"]))

    assert (await client.post(f"{AUTH}/logout-all")).status_code == 204

    assert (await client.get("/api/v1/users/me", headers=phone)).status_code == 401


async def test_logout_refuses_a_foreign_page_and_keeps_the_session(client, make_user):
    await sign_in(client, make_user("an@example.com"))

    response = await client.post(
        f"{AUTH}/logout", headers={"Origin": "https://evil.example"}
    )

    assert response.status_code == 403
    assert (await client.get("/api/v1/users/me")).status_code == 200


async def test_logout_with_no_session_at_all_is_quiet(client):
    response = await client.post(f"{AUTH}/logout")

    assert response.status_code == 204


async def test_a_bearer_logout_needs_no_origin(client, make_user, login):
    headers = await login(make_user("an@example.com"))
    client.headers.pop("Origin", None)

    response = await client.post(f"{AUTH}/logout", headers=headers)

    assert response.status_code == 204
    assert (await client.get("/api/v1/users/me", headers=headers)).status_code == 401
