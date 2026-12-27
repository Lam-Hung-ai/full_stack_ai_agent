"""Login sessions: login, refresh rotation, reuse detection, logout (QD-12)."""

import asyncio

import pytest

from app.common.tokens import digest
from tests.support.transactions import someone_waits_for_a_lock

AUTH = "/api/v1/auth"


async def test_register_creates_user_with_personal_workspace(client, db):
    response = await client.post(
        f"{AUTH}/register",
        json={"email": " Lan@Example.com ", "name": "Lan", "password": "Str0ng!pass"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["email"] == "lan@example.com"
    assert "password" not in response.text
    rows = db(
        "SELECT kind FROM chat_app.workspaces WHERE personal_user_id = %s",
        (body["id"],),
    )
    assert rows == [{"kind": "personal"}]


async def test_register_rejects_duplicates_and_weak_passwords(client, make_user):
    make_user("taken@example.com")
    duplicate = await client.post(
        f"{AUTH}/register",
        json={"email": "taken@example.com", "name": "X", "password": "Str0ng!pass"},
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "email_exists"

    weak = await client.post(
        f"{AUTH}/register",
        json={"email": "new@example.com", "name": "X", "password": "password"},
    )
    assert weak.status_code == 422


async def test_register_can_be_disabled(client, monkeypatch):
    from app.config.settings import get_settings

    monkeypatch.setattr(get_settings(), "registration_enabled", False)
    response = await client.post(
        f"{AUTH}/register",
        json={"email": "a@example.com", "name": "A", "password": "Str0ng!pass"},
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "registration_disabled"


async def test_login_sets_http_only_refresh_cookie(client, make_user):
    make_user("an@example.com")
    response = await client.post(
        f"{AUTH}/login", json={"email": "an@example.com", "password": "Str0ng!pass"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer" and body["expires_in"] == 900
    cookie = response.headers.get_list("set-cookie")[0]
    assert cookie.startswith("refresh_token=")
    assert "HttpOnly" in cookie and "SameSite=strict" in cookie
    assert "Path=/api/v1/auth" in cookie
    assert "refresh_token" not in body


async def test_login_gives_one_answer_for_every_failure(client, make_user):
    make_user("an@example.com")
    make_user("off@example.com", active=False)
    attempts = [
        {"email": "an@example.com", "password": "Wrong!pass1"},
        {"email": "nobody@example.com", "password": "Str0ng!pass"},
        {"email": "off@example.com", "password": "Str0ng!pass"},
    ]
    for attempt in attempts:
        response = await client.post(f"{AUTH}/login", json=attempt)
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "invalid_credentials"


async def test_refresh_rotates_within_the_family(client, db, make_user):
    make_user("an@example.com")
    await client.post(
        f"{AUTH}/login", json={"email": "an@example.com", "password": "Str0ng!pass"}
    )
    first = client.cookies["refresh_token"]

    response = await client.post(f"{AUTH}/refresh")
    assert response.status_code == 200
    second = client.cookies["refresh_token"]
    assert second != first

    rows = db(
        "SELECT token_hash, family_id, consumed_at IS NOT NULL AS consumed "
        "FROM chat_app.refresh_tokens ORDER BY created_at"
    )
    assert [row["token_hash"] for row in rows] == [digest(first), digest(second)]
    assert rows[0]["family_id"] == rows[1]["family_id"]
    assert [row["consumed"] for row in rows] == [True, False]


async def test_reused_refresh_token_revokes_the_session(client, make_user, monkeypatch):
    from app.config.settings import get_settings

    monkeypatch.setattr(get_settings(), "refresh_reuse_grace_seconds", 0)
    make_user("an@example.com")
    login = await client.post(
        f"{AUTH}/login", json={"email": "an@example.com", "password": "Str0ng!pass"}
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    stolen = client.cookies["refresh_token"]
    await client.post(f"{AUTH}/refresh")

    client.cookies.clear()
    client.cookies.set("refresh_token", stolen)
    reuse = await client.post(f"{AUTH}/refresh")
    assert reuse.status_code == 401
    assert reuse.json()["error"]["code"] == "refresh_reuse"

    # Every token of the family is dead, including access tokens.
    me = await client.get("/api/v1/users/me", headers=headers)
    assert me.status_code == 401
    assert me.json()["error"]["code"] == "session_revoked"


async def test_token_presented_again_within_grace_keeps_the_session(
    client, db, make_user
):
    """Two tabs loading at once present the same cookie (QD-18)."""
    make_user("an@example.com")
    await client.post(
        f"{AUTH}/login", json={"email": "an@example.com", "password": "Str0ng!pass"}
    )
    shared = client.cookies["refresh_token"]
    first = await client.post(f"{AUTH}/session")
    client.cookies.clear()
    client.cookies.set("refresh_token", shared)
    second = await client.post(f"{AUTH}/session")
    assert first.status_code == second.status_code == 200
    assert db(
        "SELECT count(*) AS n FROM chat_app.refresh_tokens WHERE revoked_at IS NOT NULL"
    ) == [{"n": 0}]


async def test_refresh_requires_a_cookie_and_a_trusted_origin(client, make_user):
    missing = await client.post(f"{AUTH}/refresh")
    assert missing.json()["error"]["code"] == "invalid_refresh_token"

    make_user("an@example.com")
    await client.post(
        f"{AUTH}/login", json={"email": "an@example.com", "password": "Str0ng!pass"}
    )
    foreign = await client.post(
        f"{AUTH}/refresh", headers={"Origin": "https://evil.example"}
    )
    assert foreign.status_code == 403
    assert foreign.json()["error"]["code"] == "untrusted_origin"


@pytest.mark.parametrize(
    ("headers", "allowed"),
    [
        # What our own page sends.
        ({"Origin": "http://localhost:3000"}, True),
        ({"Origin": "http://localhost:3000", "Sec-Fetch-Site": "same-origin"}, True),
        ({"Sec-Fetch-Site": "same-origin"}, True),
        # Another site, a sibling subdomain, a typed URL, a null origin.
        ({"Origin": "https://evil.example"}, False),
        ({"Origin": "https://evil.example", "Sec-Fetch-Site": "cross-site"}, False),
        ({"Origin": "http://localhost:3000", "Sec-Fetch-Site": "cross-site"}, False),
        ({"Origin": "http://localhost:3000", "Sec-Fetch-Site": "same-site"}, False),
        ({"Origin": "http://localhost:3000", "Sec-Fetch-Site": "none"}, False),
        ({"Origin": "null"}, False),
        # A prefix or suffix of an allowed origin is not the origin.
        ({"Origin": "http://localhost:3000.evil.example"}, False),
        ({"Origin": "http://localhost:30001"}, False),
        # Not a page: neither header.
        ({}, False),
    ],
)
async def test_cookie_endpoints_apply_the_same_origin_rule(client, headers, allowed):
    # Make the request look like it came from a client with exactly these headers.
    client.headers.pop("Origin", None)
    for endpoint in ("refresh", "session"):
        response = await client.post(f"{AUTH}/{endpoint}", headers=headers)
        if allowed:
            # Past the origin check, the missing cookie is what stops it.
            assert response.json()["error"]["code"] == "invalid_refresh_token"
        else:
            assert response.status_code == 403
            assert response.json()["error"]["code"] == "untrusted_origin"


async def test_session_returns_user_and_workspaces(client, make_user):
    user = make_user("an@example.com", name="An")
    await client.post(
        f"{AUTH}/login", json={"email": "an@example.com", "password": "Str0ng!pass"}
    )
    response = await client.post(f"{AUTH}/session")
    assert response.status_code == 200
    body = response.json()
    assert body["user"]["name"] == "An"
    assert body["workspaces"] == [
        {
            "id": str(user.personal_workspace_id),
            "kind": "personal",
            "name": None,
            "organization_id": None,
        }
    ]
    me = await client.get(
        "/api/v1/users/me", headers={"Authorization": f"Bearer {body['access_token']}"}
    )
    assert me.status_code == 200


async def test_logout_ends_only_the_current_session(client, make_user, login):
    user = make_user("an@example.com")
    phone = await login(user)
    laptop = await login(user)

    response = await client.post(f"{AUTH}/logout", headers=laptop)
    assert response.status_code == 204
    assert (await client.get("/api/v1/users/me", headers=laptop)).status_code == 401
    assert (await client.get("/api/v1/users/me", headers=phone)).status_code == 200

    await client.post(f"{AUTH}/logout-all", headers=phone)
    assert (await client.get("/api/v1/users/me", headers=phone)).status_code == 401


async def test_protected_routes_require_a_valid_token(client):
    missing = await client.get("/api/v1/users/me")
    assert missing.status_code == 401
    assert missing.json()["error"]["code"] == "authentication_required"

    forged = await client.get(
        "/api/v1/users/me", headers={"Authorization": "Bearer not-a-jwt"}
    )
    assert forged.json()["error"]["code"] == "invalid_access_token"


async def test_auth_is_rate_limited(client, monkeypatch):
    from app.config.settings import get_settings

    monkeypatch.setattr(get_settings(), "auth_rate_limit", 2)
    payload = {"email": "x@example.com", "password": "Wrong!pass1"}
    codes = [
        (await client.post(f"{AUTH}/login", json=payload)).status_code for _ in range(3)
    ]
    assert codes == [401, 401, 429]


async def test_failed_logins_do_not_lock_out_session_reads(client, monkeypatch):
    """Every page load reads the session: it has a bucket of its own."""
    from app.config.settings import get_settings

    monkeypatch.setattr(get_settings(), "auth_rate_limit", 2)
    payload = {"email": "x@example.com", "password": "Wrong!pass1"}
    for _ in range(3):
        await client.post(f"{AUTH}/login", json=payload)
    session = await client.post(f"{AUTH}/session")
    assert session.status_code != 429


@pytest.mark.parametrize("signed_in_by", ["access token", "refresh cookie"])
async def test_logging_out_everywhere_ends_a_session_being_refreshed(
    client, db, make_user, login, monkeypatch, signed_in_by
):
    """The refresh has issued the next token but not committed: a logout that
    does not see it would leave that session alive."""
    from app.modules.auth.repository import AuthRepository

    headers = await login(make_user("an@example.com"))
    issue, issued, commit = (
        AuthRepository.add_refresh_token,
        asyncio.Event(),
        asyncio.Event(),
    )

    async def held_open(self, **token):
        await issue(self, **token)
        issued.set()
        await commit.wait()

    monkeypatch.setattr(AuthRepository, "add_refresh_token", held_open)
    refresh = asyncio.create_task(client.post(f"{AUTH}/refresh"))
    await issued.wait()
    logout = asyncio.create_task(
        client.post(
            f"{AUTH}/logout-all",
            headers=headers if signed_in_by == "access token" else {},
        )
    )
    await someone_waits_for_a_lock(db)
    commit.set()

    assert (await logout).status_code == 204
    refreshed = (await refresh).json()["access_token"]
    me = await client.get(
        "/api/v1/users/me", headers={"Authorization": f"Bearer {refreshed}"}
    )
    assert me.status_code == 401
    alive = db("SELECT 1 FROM chat_app.refresh_tokens WHERE revoked_at IS NULL")
    assert alive == []
