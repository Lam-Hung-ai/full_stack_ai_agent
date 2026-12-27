"""Hashing a password and sending a letter are slow: neither may keep a database
transaction open, or a slow mail server or a full thread pool would use up the
connection pool (backend AGENTS section 10)."""

import pytest

from app.modules.auth import credentials
from tests.support.transactions import open_transactions

AUTH = "/api/v1/auth"
PASSWORD = "Str0ng!pass"
NEW_PASSWORD = "N3w-str0ng!pass"


@pytest.fixture
def while_hashing(monkeypatch):
    """Call `look` each time a password is hashed or verified."""

    def install(look):
        real = credentials.run_in_threadpool

        async def watched(function, *args):
            look()
            return await real(function, *args)

        monkeypatch.setattr(credentials, "run_in_threadpool", watched)

    return install


@pytest.fixture
def open_while_sending(client, db):
    """Open transactions at the moment each letter is sent, by purpose."""
    from app.infrastructure.email import get_mailer
    from app.main import app

    seen = {}

    class Mailer:
        async def send(self, letter):
            seen[letter.purpose] = open_transactions(db)

    app.dependency_overrides[get_mailer] = Mailer
    yield seen
    app.dependency_overrides.pop(get_mailer)


async def test_no_transaction_is_open_while_a_letter_is_sent(
    client, make_user, make_organization, login, open_while_sending
):
    owner = make_user("owner@example.com")
    organization_id, _ = make_organization(owner)
    headers = await login(owner)

    await client.post(
        f"{AUTH}/register",
        json={"email": "b@example.com", "name": "B", "password": PASSWORD},
    )
    await client.post(f"{AUTH}/password-reset/request", json={"email": owner.email})
    invited = await client.post(
        f"/api/v1/organizations/{organization_id}/invitations",
        json={"email": "c@example.com"},
        headers=headers,
    )
    assert invited.status_code == 201, invited.text
    assert open_while_sending == {
        "email_verify": 0,
        "password_reset": 0,
        "invitation": 0,
    }


async def test_no_transaction_is_open_while_a_password_is_hashed(
    client, db, make_user, make_organization, login, mailbox, while_hashing
):
    owner = make_user("owner@example.com")
    organization_id, _ = make_organization(owner)
    headers = await login(owner)
    await client.post(
        f"/api/v1/organizations/{organization_id}/invitations",
        json={"email": "c@example.com"},
        headers=headers,
    )
    await client.post(f"{AUTH}/password-reset/request", json={"email": owner.email})
    seen = []
    while_hashing(lambda: seen.append(open_transactions(db)))

    answers = [
        await client.post(path, json=json)
        for path, json in (
            (f"{AUTH}/login", {"email": owner.email, "password": PASSWORD}),
            (f"{AUTH}/login", {"email": owner.email, "password": "wrong"}),
            (
                f"{AUTH}/register",
                {"email": "b@example.com", "name": "B", "password": PASSWORD},
            ),
            (
                "/api/v1/invitations/register",
                {
                    "token": mailbox.token("invitation"),
                    "name": "C",
                    "password": PASSWORD,
                },
            ),
            (
                f"{AUTH}/password-reset/confirm",
                {"token": mailbox.token("password_reset"), "password": NEW_PASSWORD},
            ),
        )
    ]
    assert [answer.status_code for answer in answers] == [200, 401, 201, 201, 204]
    assert seen == [0, 0, 0, 0, 0]


@pytest.mark.parametrize(
    "change",
    [
        "UPDATE chat_app.user_accounts SET password_hash = 'reset meanwhile'",
        "UPDATE chat_app.users SET is_active = false",
    ],
    ids=["password reset", "account disabled"],
)
async def test_a_login_loses_to_a_change_made_while_it_verified(
    client, db, make_user, while_hashing, change
):
    """The password was right when it was read; the session would outlive the
    reset that was meant to end every session."""
    user = make_user("an@example.com")
    while_hashing(lambda: db(change))
    # The change would wait for ever for a lock held by the login itself.
    db("SET lock_timeout = '1s'")
    try:
        response = await client.post(
            f"{AUTH}/login", json={"email": user.email, "password": PASSWORD}
        )
    finally:
        db("RESET lock_timeout")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_credentials"
    assert db("SELECT 1 FROM chat_app.refresh_tokens") == []
