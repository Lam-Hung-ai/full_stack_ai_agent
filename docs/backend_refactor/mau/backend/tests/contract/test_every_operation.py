"""Every operation of the API, called by three kinds of people.

Operations and request bodies come from the OpenAPI document, so a new route is
covered the day it is added."""

import re
from uuid import uuid4

import pytest
import schemathesis
from hypothesis import HealthCheck, given, settings

from tests.fixtures.auth import PASSWORD

# Besides `/auth/`, which is how a visitor becomes a user.
ANYONE = {
    "GET /health",
    "POST /api/v1/invitations/preview",
    "POST /api/v1/invitations/register",
    # Whoever holds the link may read it (QD-28).
    "GET /api/v1/shares/{token}",
    "GET /api/v1/shares/{token}/files/{file_id}",
}


@pytest.fixture
def operations(pg, make_redis, monkeypatch):
    from app.infrastructure import redis
    from app.main import app

    monkeypatch.setattr(redis, "create_redis", make_redis)
    schema = schemathesis.openapi.from_asgi("/openapi.json", app)
    operations = schema.get_all_operations()
    found = [item.ok() for item in operations]  # pyrefly: ignore[missing-attribute]
    # test_errors.py adds crash routes to the same app.
    return [o for o in found if "/auth/" not in o.path and "/__test/" not in o.path]


@pytest.fixture
def alice(make_user):
    return make_user("alice@example.com")


@pytest.fixture
def ids(db, alice, make_organization):
    """What a path can name; everything that exists is Alice's."""
    organization, workspace = make_organization(alice)
    (chat,) = db(
        "INSERT INTO chat_app.conversations (workspace_id, owner_user_id) "
        "VALUES (%s, %s) RETURNING id",
        (workspace, alice.id),
    )
    (folder,) = db(
        "INSERT INTO chat_app.conversation_folders (workspace_id, owner_user_id, name) "
        "VALUES (%s, %s, 'Của Alice') RETURNING id",
        (workspace, alice.id),
    )
    return {
        "organization_id": organization,
        "workspace_id": workspace,
        "conversation_id": chat["id"],
        "folder_id": folder["id"],
        "purpose": "chat",
    }


@pytest.fixture
def sign_in(pg):
    from fastapi.testclient import TestClient

    from app.main import app

    def do(user):
        with TestClient(app, headers={"Origin": "http://localhost:3000"}) as http:
            account = {"email": user.email, "password": PASSWORD}
            token = http.post("/api/v1/auth/login", json=account).json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    return do


def answers(operation, ids, headers=None, examples=10):
    """The status codes of one operation for generated input on the given ids."""
    names = re.findall(r"{(\w+)}", operation.path)
    codes = set()

    # The same input every time: a gate that flickers teaches people to retry.
    @settings(
        max_examples=examples,
        derandomize=True,
        database=None,
        deadline=None,
        suppress_health_check=list(HealthCheck),
    )
    @given(case=operation.as_strategy())
    def ask(case):
        case.path_parameters = {n: str(ids.get(n) or uuid4()) for n in names}
        case.headers.pop("Authorization", None)
        codes.add(case.call(headers=headers).status_code)

    ask()
    return codes


def test_a_visitor_gets_in_only_where_anyone_may(operations, ids):
    asked = {o.label: answers(o, ids, examples=2) for o in operations}
    open_to_all = {name for name, codes in asked.items() if codes != {401}}
    assert open_to_all == ANYONE


def test_nobody_else_gets_what_is_alices(
    operations, ids, alice, make_user, add_member, sign_in
):
    colleague = make_user("carol@example.com")
    add_member(ids["organization_id"], colleague)
    owner, stranger, member = map(
        sign_in, (alice, make_user("bob@example.com"), colleague)
    )
    let_in = set()
    for item in (o for o in operations if "{" in o.path and o.label not in ANYONE):
        names = set(re.findall(r"{(\w+)}", item.path))
        if item.label.startswith("GET") and names <= ids.keys():
            # Alice's own things open for her, or refusing others proves nothing.
            # (404: she has not shared the chat.)
            assert answers(item, ids, owner, 3) & {200, 404}, item.label
        codes = answers(item, ids, stranger)
        if names & {
            "conversation_id",
            "folder_id",
        }:  # private inside the organization too
            codes |= answers(item, ids, member)
        if any(code < 400 for code in codes):
            let_in.add(item.label)
    assert not let_in


def test_no_input_crashes_the_server(operations, ids, db, alice, sign_in):
    db("UPDATE chat_app.users SET is_superuser = true WHERE id = %s", (alice.id,))
    owner = sign_in(alice)
    asked = {o.label: answers(o, ids, owner, examples=25) for o in operations}
    assert not {name for name, codes in asked.items() if 500 in codes}
