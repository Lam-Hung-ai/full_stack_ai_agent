"""A chat is private to its owner, even inside a shared organization
workspace (decisions §1): another member cannot rename, delete or download
from it, and the repository refuses such a write on its own (S14)."""

from uuid import uuid4

import pytest
from sqlalchemy.exc import NoResultFound

from tests.api.files.test_files import PNG, upload
from tests.support.chat import body, new_conversation, send


async def test_another_member_cannot_change_or_read_files_of_a_chat(
    client, db, storage, make_user, make_organization, add_member, login, scripted_model
):
    # `storage` is the fake: without it the file route answers 503 on a machine
    # that has no object storage credentials in its .env (CI) before it checks
    # who is asking.
    alice = make_user("alice@example.com")
    bob = make_user("bob@example.com")
    org, workspace = make_organization(alice)
    add_member(org, bob)
    alice_headers = await login(alice)
    created = await client.post(
        f"/api/v1/workspaces/{workspace}/conversations",
        json={"title": "Của Alice"},
        headers=alice_headers,
    )
    conversation_id = created.json()["id"]
    scripted_model("Chào")
    await send(client, conversation_id, alice_headers, body("Chào"))
    bob_headers = await login(bob)

    attempts = (
        ("PATCH", f"/api/v1/conversations/{conversation_id}", {"title": "Của Bob"}),
        ("DELETE", f"/api/v1/conversations/{conversation_id}", None),
        ("GET", f"/api/v1/conversations/{conversation_id}/files/{uuid4()}", None),
    )
    for method, path, payload in attempts:
        response = await client.request(method, path, json=payload, headers=bob_headers)
        assert response.status_code == 404, (path, response.text)

    (row,) = db(
        "SELECT title, deleted_at FROM chat_app.conversations WHERE id = %s",
        (conversation_id,),
    )
    assert (row["title"], row["deleted_at"]) == ("Của Alice", None)


async def test_a_file_opens_only_through_the_chat_it_is_in(
    client, storage, make_user, login, scripted_model
):
    """Knowing a file id is not enough: one's own chat is no way to it."""
    scripted_model("ok")
    alice, bob = make_user("alice@example.com"), make_user("bob@example.com")
    alice_headers, bob_headers = await login(alice), await login(bob)
    workspace = alice.personal_workspace_id
    secret = (
        await upload(
            client, storage, alice_headers, workspace, "a.png", "image/png", PNG
        )
    ).json()
    alices_chat = await new_conversation(client, alice, alice_headers)
    question = body("Ảnh")
    question["turn"]["file_ids"] = [secret["id"]]
    await send(client, alices_chat, alice_headers, question)
    bobs_chat = await new_conversation(client, bob, bob_headers)

    through_bobs_chat = await client.get(
        f"/api/v1/conversations/{bobs_chat}/files/{secret['id']}", headers=bob_headers
    )
    assert through_bobs_chat.status_code == 404


async def test_repository_writes_only_the_owners_chat(client, make_user, login):
    from app.infrastructure.database.session import open_session
    from app.modules.conversations.repository import ConversationRepository

    alice = make_user("alice@example.com")
    bob = make_user("bob@example.com")
    headers = await login(alice)
    created = await client.post(
        f"/api/v1/workspaces/{alice.personal_workspace_id}/conversations",
        json={"title": "Của Alice"},
        headers=headers,
    )
    conversation_id = created.json()["id"]

    async with open_session() as session:
        repository = ConversationRepository(session)
        with pytest.raises(NoResultFound):
            await repository.update(
                conversation_id=conversation_id, owner_user_id=bob.id, title="Bob"
            )
        await session.rollback()
        await repository.soft_delete(
            conversation_id=conversation_id, owner_user_id=bob.id
        )
        await session.commit()

    chat = await client.get(f"/api/v1/conversations/{conversation_id}", headers=headers)
    assert chat.status_code == 200
    assert chat.json()["title"] == "Của Alice"
