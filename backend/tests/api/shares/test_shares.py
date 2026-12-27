"""Share snapshots and copies (O03, O04; database phase 1 §7–9, QD-28)."""

import asyncio

from tests.api.files.test_files import PNG, upload
from tests.support.chat import body, history, new_conversation, send, stream_turn


async def chat_with_branches(client, user, headers):
    """A chat with a regenerated answer: two versions under one question."""
    conversation_id = await new_conversation(client, user, headers)
    await send(client, conversation_id, headers, body("Câu hỏi"))
    answer = (await history(client, conversation_id, headers))["data"][-1]["id"]
    await stream_turn(
        client,
        f"/api/v1/conversations/{conversation_id}/turns/{answer}/regenerate",
        headers,
    )
    return conversation_id


async def share(client, conversation_id, headers):
    response = await client.post(
        f"/api/v1/conversations/{conversation_id}/share", headers=headers
    )
    assert response.status_code == 200, response.text
    return response.json()


def token_of(url):
    return url.rsplit("/", 1)[1]


async def test_public_share_shows_the_whole_tree_to_anyone(
    client, make_user, login, scripted_model
):
    scripted_model("Trả lời một", "Trả lời hai")
    user = make_user("an@example.com")
    headers = await login(user)
    conversation_id = await chat_with_branches(client, user, headers)

    shared = await share(client, conversation_id, headers)
    assert shared["mode"] == "public" and shared["version"] == 1
    view = await client.get(f"/api/v1/shares/{token_of(shared['url'])}")
    assert view.status_code == 200
    data = view.json()
    assert data["can_copy"] is False
    answers = [m for m in data["turns"] if m["role"] == "assistant"]
    assert len(answers) == 2
    assert len(answers[0]["sibling_ids"]) == 2
    assert data["current_turn_id"] == answers[1]["id"]

    # The link is the same when asked again, and after a new version.
    again = (
        await client.get(
            f"/api/v1/conversations/{conversation_id}/share", headers=headers
        )
    ).json()
    assert again["url"] == shared["url"]
    republished = await share(client, conversation_id, headers)
    assert republished["url"] == shared["url"] and republished["version"] == 2


async def test_revoked_or_deleted_share_is_gone(
    client, make_user, login, scripted_model
):
    scripted_model("Một", "Hai")
    user = make_user("an@example.com")
    headers = await login(user)
    conversation_id = await new_conversation(client, user, headers)
    await send(client, conversation_id, headers, body("Câu hỏi"))
    token = token_of((await share(client, conversation_id, headers))["url"])

    revoked = await client.delete(
        f"/api/v1/conversations/{conversation_id}/share", headers=headers
    )
    assert revoked.status_code == 204
    assert (await client.get(f"/api/v1/shares/{token}")).status_code == 404

    token = token_of((await share(client, conversation_id, headers))["url"])
    await client.delete(f"/api/v1/conversations/{conversation_id}", headers=headers)
    assert (await client.get(f"/api/v1/shares/{token}")).status_code == 404


async def test_organization_share_needs_an_active_member(
    client, make_user, make_organization, add_member, assign_role, login, scripted_model
):
    scripted_model("Nội bộ")
    owner = make_user("owner@example.com")
    colleague = make_user("colleague@example.com")
    outsider = make_user("out@example.com")
    organization_id, workspace_id = make_organization(owner)
    assign_role(organization_id, add_member(organization_id, colleague), "member")
    headers = await login(owner)
    chat = await client.post(
        f"/api/v1/workspaces/{workspace_id}/conversations", json={}, headers=headers
    )
    conversation_id = chat.json()["id"]
    await send(client, conversation_id, headers, body("Kế hoạch quý"))
    shared = await share(client, conversation_id, headers)
    assert shared["mode"] == "organization"
    url = f"/api/v1/shares/{token_of(shared['url'])}"

    assert (await client.get(url)).status_code == 404
    assert (await client.get(url, headers=await login(outsider))).status_code == 404
    member_view = await client.get(url, headers=await login(colleague))
    assert member_view.status_code == 200
    assert member_view.json()["can_copy"] is True


async def test_copying_an_organization_share_needs_the_right_to_chat_there(
    client,
    db,
    make_user,
    make_organization,
    add_member,
    assign_role,
    login,
    storage,
    scripted_model,
):
    scripted_model("Nội bộ")
    owner = make_user("owner@example.com")
    colleague = make_user("colleague@example.com")
    organization_id, workspace_id = make_organization(owner)
    member_id = add_member(organization_id, colleague)
    headers = await login(owner)
    chat = await client.post(
        f"/api/v1/workspaces/{workspace_id}/conversations", json={}, headers=headers
    )
    conversation_id = chat.json()["id"]
    await send(client, conversation_id, headers, body("Kế hoạch quý"))
    token = token_of((await share(client, conversation_id, headers))["url"])
    colleague_headers = await login(colleague)

    async def copy():
        return await client.post(
            f"/api/v1/shares/{token}/copy",
            json={"client_request_id": "r1"},
            headers=colleague_headers,
        )

    # A member without a role reads the share but may not create a chat.
    assert (await copy()).status_code == 403
    chats = "SELECT id FROM chat_app.conversations WHERE owner_user_id = %s"
    assert db(chats, (colleague.id,)) == []

    assign_role(organization_id, member_id, "member")
    copied = await copy()
    assert copied.status_code == 200, copied.text
    # It stays inside the organization.
    assert copied.json()["workspace_id"] == str(workspace_id)


async def test_busy_chat_cannot_be_shared(client, make_user, login, scripted_model):
    model = scripted_model(" ".join(f"từ{i}" for i in range(40)), word_delay=0.02)
    user = make_user("an@example.com")
    headers = await login(user)
    conversation_id = await new_conversation(client, user, headers)
    turn = asyncio.create_task(send(client, conversation_id, headers, body("Đếm")))
    for _ in range(500):
        if model.streamed_words >= 3:
            break
        await asyncio.sleep(0.01)

    response = await client.post(
        f"/api/v1/conversations/{conversation_id}/share", headers=headers
    )
    await turn
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conversation_busy"


async def test_copy_continues_as_a_private_chat_with_new_files(
    client, db, make_user, login, storage, scripted_model
):
    scripted_model("Ảnh đỏ", "Tiếp tục")
    owner = make_user("an@example.com")
    reader = make_user("binh@example.com")
    headers = await login(owner)
    image = (
        await upload(
            client,
            storage,
            headers,
            owner.personal_workspace_id,
            "a.png",
            "image/png",
            PNG,
        )
    ).json()
    conversation_id = await new_conversation(client, owner, headers)
    payload = body("Ảnh gì?")
    payload["turn"]["file_ids"] = [image["id"]]
    await send(client, conversation_id, headers, payload)
    token = token_of((await share(client, conversation_id, headers))["url"])
    reader_headers = await login(reader)

    anonymous = await client.post(
        f"/api/v1/shares/{token}/copy", json={"client_request_id": "r1"}
    )
    assert anonymous.status_code == 401
    copied = await client.post(
        f"/api/v1/shares/{token}/copy",
        json={"client_request_id": "r1"},
        headers=reader_headers,
    )
    assert copied.status_code == 200, copied.text
    target = copied.json()
    assert target["workspace_id"] == str(reader.personal_workspace_id)
    retry = await client.post(
        f"/api/v1/shares/{token}/copy",
        json={"client_request_id": "r1"},
        headers=reader_headers,
    )
    assert retry.json() == target

    rows = (await history(client, target["conversation_id"], reader_headers))["data"]
    question = rows[0]["content"][0]["content"]
    new_file = next(part for part in question if part.get("type") == "image")
    assert new_file["id"] != image["id"]
    (stored,) = db(
        "SELECT * FROM chat_app.stored_files WHERE id = %s", (new_file["id"],)
    )
    assert stored["uploaded_by"] == reader.id
    assert stored["object_key"].startswith(
        f"private/workspaces/{reader.personal_workspace_id}/"
    )
    assert stored["object_key"] in storage.keys()
    link = await client.get(
        f"/api/v1/conversations/{target['conversation_id']}/files/{new_file['id']}",
        headers=reader_headers,
    )
    assert link.status_code == 200

    # The copy is the reader's own: it continues, the source is untouched.
    status, _ = await send(
        client,
        target["conversation_id"],
        reader_headers,
        body("Thêm?", parent=rows[-1]["id"]),
    )
    assert status == 200
    assert len((await history(client, conversation_id, headers))["data"]) == 2


async def test_shared_files_follow_the_link(
    client, make_user, login, storage, scripted_model
):
    scripted_model("ok")
    owner = make_user("an@example.com")
    headers = await login(owner)
    image = (
        await upload(
            client,
            storage,
            headers,
            owner.personal_workspace_id,
            "a.png",
            "image/png",
            PNG,
        )
    ).json()
    loose = (
        await upload(
            client,
            storage,
            headers,
            owner.personal_workspace_id,
            "b.png",
            "image/png",
            PNG,
        )
    ).json()
    conversation_id = await new_conversation(client, owner, headers)
    payload = body("Ảnh")
    payload["turn"]["file_ids"] = [image["id"]]
    await send(client, conversation_id, headers, payload)
    token = token_of((await share(client, conversation_id, headers))["url"])

    ok = await client.get(f"/api/v1/shares/{token}/files/{image['id']}")
    assert ok.status_code == 200
    other = await client.get(f"/api/v1/shares/{token}/files/{loose['id']}")
    assert other.status_code == 404


async def test_unfinished_copy_stays_hidden_and_is_purged(
    client, db, make_user, login, storage, scripted_model
):
    from datetime import timedelta

    from app.infrastructure.database.session import open_session
    from app.infrastructure.storage.exceptions import ObjectStorageError
    from app.modules.shares.copies import purge_abandoned_copies

    scripted_model("Ảnh đỏ")
    owner = make_user("an@example.com")
    reader = make_user("binh@example.com")
    headers = await login(owner)
    image = (
        await upload(
            client,
            storage,
            headers,
            owner.personal_workspace_id,
            "a.png",
            "image/png",
            PNG,
        )
    ).json()
    conversation_id = await new_conversation(client, owner, headers)
    payload = body("Ảnh gì?")
    payload["turn"]["file_ids"] = [image["id"]]
    await send(client, conversation_id, headers, payload)
    token = token_of((await share(client, conversation_id, headers))["url"])
    reader_headers = await login(reader)

    async def broken_copy(**_):
        raise ObjectStorageError("down")

    copy_object = storage.copy_object
    storage.copy_object = broken_copy
    failed = await client.post(
        f"/api/v1/shares/{token}/copy",
        json={"client_request_id": "r1"},
        headers=reader_headers,
    )
    assert failed.status_code == 503
    (job,) = db(
        "SELECT status, target_conversation_id FROM chat_app.conversation_copy_jobs"
    )
    assert job["status"] == "failed"
    target = job["target_conversation_id"]

    # Not in the sidebar, not openable, not continuable.
    listing = await client.get(
        f"/api/v1/workspaces/{reader.personal_workspace_id}/conversations",
        headers=reader_headers,
    )
    assert all(row["id"] != str(target) for row in listing.json()["data"])
    opened = await client.get(f"/api/v1/conversations/{target}", headers=reader_headers)
    assert opened.status_code == 404

    storage.copy_object = copy_object
    objects = set(storage.keys())
    # Bytes a copy attempt managed to write before it failed.
    (written,) = db(
        "SELECT f.bucket, f.object_key FROM chat_app.conversation_copy_files c "
        "JOIN chat_app.stored_files f ON f.id = c.target_stored_file_id"
    )
    await storage.put_object(
        bucket=written["bucket"],
        object_key=written["object_key"],
        content_type="image/png",
        body=PNG,
    )
    purged = await purge_abandoned_copies(
        session_factory=open_session, storage=storage, older_than=timedelta(0)
    )
    assert purged == 1
    (job,) = db("SELECT status, last_error FROM chat_app.conversation_copy_jobs")
    assert (job["status"], job["last_error"]) == ("cancelled", "purged")
    assert storage.keys() == objects
    again = await purge_abandoned_copies(
        session_factory=open_session, storage=storage, older_than=timedelta(0)
    )
    assert again == 0


async def test_a_database_failure_is_not_reported_as_a_busy_chat(
    client, make_user, login, scripted_model, monkeypatch
):
    from sqlalchemy import text

    from app.modules.shares.repository import ShareRepository

    async def cut_off(self, **_):
        await self._session.execute(
            text("SELECT pg_terminate_backend(pg_backend_pid())")
        )

    scripted_model("Xin chào")
    user = make_user("an@example.com")
    headers = await login(user)
    conversation_id = await new_conversation(client, user, headers)
    await send(client, conversation_id, headers, body("Chào"))
    monkeypatch.setattr(ShareRepository, "add_snapshot", cut_off)

    response = await client.post(
        f"/api/v1/conversations/{conversation_id}/share", headers=headers
    )
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"


async def test_a_chat_without_a_saved_branch_is_shared_at_its_newest(
    client, db, make_user, login, scripted_model
):
    scripted_model("Một", "Hai")
    user = make_user("an@example.com")
    headers = await login(user)
    conversation_id = await chat_with_branches(client, user, headers)
    db("UPDATE chat_app.conversations SET current_turn_id = NULL")

    shared = await client.post(
        f"/api/v1/conversations/{conversation_id}/share", headers=headers
    )
    token = shared.json()["url"].rsplit("/", 1)[-1]
    seen = (await client.get(f"/api/v1/shares/{token}")).json()
    (current,) = [t for t in seen["turns"] if t["id"] == seen["current_turn_id"]]
    assert current["content"][0]["content"] == "Hai"
