"""Chat files: presigned upload, verified completion, attachment, download
and what the model receives (S7, AGENTS §17.8)."""

import pytest

from app.infrastructure.storage.exceptions import ObjectStorageError
from tests.support.chat import body, history, new_conversation, send

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
NOTE = "Doanh thu quý 3 tăng 12%.".encode()


async def upload(client, storage, headers, workspace_id, name, content_type, data):
    """The browser's three steps; returns the `complete` response."""
    declared = {
        "original_name": name,
        "content_type": content_type,
        "size_bytes": len(data),
    }
    created = await client.post(
        f"/api/v1/workspaces/{workspace_id}/uploads", json=declared, headers=headers
    )
    assert created.status_code == 201, created.text
    ticket = created.json()
    storage.put(
        ticket["upload"]["url"], data, ticket["upload"]["headers"]["Content-Type"]
    )
    return await client.post(
        f"/api/v1/workspaces/{workspace_id}/uploads/{ticket['file_id']}/complete",
        json=declared,
        headers=headers,
    )


async def test_upload_is_checked_then_recorded_under_the_final_key(
    client, db, make_user, login, storage
):
    user = make_user("an@example.com")
    headers = await login(user)
    workspace = user.personal_workspace_id

    response = await upload(
        client, storage, headers, workspace, "ảnh.png", "image/png", PNG
    )
    assert response.status_code == 201, response.text
    file = response.json()
    assert file["kind"] == "image" and file["size_bytes"] == len(PNG)
    assert storage.keys() == {f"private/workspaces/{workspace}/files/{file['id']}"}
    (row,) = db("SELECT * FROM chat_app.stored_files WHERE id = %s", (file["id"],))
    assert row["uploaded_by"] == user.id and row["visibility"] == "private"
    assert len(row["checksum_sha256"]) == 64
    assert "ảnh" not in row["object_key"]


async def test_bad_uploads_are_refused_and_leave_nothing(
    client, db, make_user, login, storage
):
    user = make_user("an@example.com")
    headers = await login(user)
    workspace = user.personal_workspace_id

    unsupported = await client.post(
        f"/api/v1/workspaces/{workspace}/uploads",
        json={
            "original_name": "x.exe",
            "content_type": "application/x-msdownload",
            "size_bytes": 10,
        },
        headers=headers,
    )
    assert unsupported.status_code == 415
    too_big = await client.post(
        f"/api/v1/workspaces/{workspace}/uploads",
        json={
            "original_name": "a.png",
            "content_type": "image/png",
            "size_bytes": 11 * 2**20,
        },
        headers=headers,
    )
    assert too_big.status_code == 422
    disguised = await upload(
        client, storage, headers, workspace, "a.png", "image/png", b"MZ" + b"\x00" * 40
    )
    assert disguised.status_code == 415
    assert disguised.json()["error"]["code"] == "file_content_mismatch"

    declared = {
        "original_name": "b.png",
        "content_type": "image/png",
        "size_bytes": len(PNG),
    }
    ticket = (
        await client.post(
            f"/api/v1/workspaces/{workspace}/uploads", json=declared, headers=headers
        )
    ).json()
    missing = await client.post(
        f"/api/v1/workspaces/{workspace}/uploads/{ticket['file_id']}/complete",
        json=declared,
        headers=headers,
    )
    assert missing.status_code == 409
    storage.put(ticket["upload"]["url"], PNG + b"extra", "image/png")
    lied = await client.post(
        f"/api/v1/workspaces/{workspace}/uploads/{ticket['file_id']}/complete",
        json=declared,
        headers=headers,
    )
    assert lied.status_code == 422
    assert storage.keys() == set()
    assert db("SELECT count(*) AS n FROM chat_app.stored_files") == [{"n": 0}]


async def test_question_with_files_reaches_the_model(
    client, db, make_user, login, storage, scripted_model
):
    model = scripted_model("Tôi thấy ảnh và ghi chú")
    user = make_user("an@example.com")
    headers = await login(user)
    workspace = user.personal_workspace_id
    image = (
        await upload(client, storage, headers, workspace, "a.png", "image/png", PNG)
    ).json()
    note = (
        await upload(
            client, storage, headers, workspace, "note.txt", "text/plain", NOTE
        )
    ).json()
    conversation_id = await new_conversation(client, user, headers)

    payload = body("Xem giúp")
    payload["turn"]["file_ids"] = [image["id"], note["id"]]
    status, _ = await send(client, conversation_id, headers, payload)
    assert status == 200

    question = (await history(client, conversation_id, headers))["data"][0]
    parts = question["content"][0]["content"]
    assert [part["type"] for part in parts] == ["text", "image", "document"]
    assert parts[1]["id"] == image["id"]
    assert parts[1]["source"]["value"] == f"stored-file:{image['id']}"
    links = db(
        "SELECT stored_file_id FROM chat_app.turn_files WHERE turn_id = %s",
        (question["id"],),
    )
    assert {str(row["stored_file_id"]) for row in links} == {image["id"], note["id"]}

    prompt = model.prompts[0][-1].content
    blocks = {block["type"]: block for block in prompt if isinstance(block, dict)}
    # The picture's bytes, not the stored placeholder.
    assert blocks["image_url"]["image_url"]["url"].startswith("data:image/png;base64,")
    texts = [block["text"] for block in prompt if block.get("type") == "text"]
    assert any("Doanh thu quý 3" in text for text in texts)


async def test_only_own_files_of_this_workspace_attach(
    client, make_user, make_organization, login, storage, scripted_model
):
    scripted_model("ok")
    owner = make_user("an@example.com")
    other = make_user("binh@example.com")
    _, org_workspace = make_organization(owner)
    headers = await login(owner)
    personal = (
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
    others = (
        await upload(
            client,
            storage,
            await login(other),
            other.personal_workspace_id,
            "b.png",
            "image/png",
            PNG,
        )
    ).json()

    chat = await client.post(
        f"/api/v1/workspaces/{org_workspace}/conversations", json={}, headers=headers
    )
    for file_id in (personal["id"], others["id"]):
        payload = body("Xem")
        payload["turn"]["file_ids"] = [file_id]
        status, error = await send(client, chat.json()["id"], headers, payload)
        assert status == 422
        assert error["error"]["code"] == "invalid_file"


async def test_download_needs_the_chat_and_the_link(
    client, make_user, login, storage, scripted_model
):
    scripted_model("ok")
    user = make_user("an@example.com")
    stranger = make_user("binh@example.com")
    headers = await login(user)
    workspace = user.personal_workspace_id
    attached = (
        await upload(client, storage, headers, workspace, "a.png", "image/png", PNG)
    ).json()
    loose = (
        await upload(client, storage, headers, workspace, "b.png", "image/png", PNG)
    ).json()
    conversation_id = await new_conversation(client, user, headers)
    payload = body("Ảnh")
    payload["turn"]["file_ids"] = [attached["id"]]
    await send(client, conversation_id, headers, payload)
    url = f"/api/v1/conversations/{conversation_id}/files"

    ok = await client.get(f"{url}/{attached['id']}", headers=headers)
    assert ok.status_code == 200
    assert ok.json()["url"].endswith("?inline")
    unlinked = await client.get(f"{url}/{loose['id']}", headers=headers)
    assert unlinked.status_code == 404
    foreign = await client.get(f"{url}/{attached['id']}", headers=await login(stranger))
    assert foreign.status_code == 404


async def test_regenerating_gives_the_model_the_files_again(
    client, make_user, login, storage, scripted_model
):
    model = scripted_model("Lần một", "Lần hai")
    user = make_user("an@example.com")
    headers = await login(user)
    image = (
        await upload(
            client,
            storage,
            headers,
            user.personal_workspace_id,
            "a.png",
            "image/png",
            PNG,
        )
    ).json()
    conversation_id = await new_conversation(client, user, headers)
    payload = body("Ảnh gì?")
    payload["turn"]["file_ids"] = [image["id"]]
    await send(client, conversation_id, headers, payload)
    answer = (await history(client, conversation_id, headers))["data"][-1]["id"]

    status, _ = await send_regenerate(client, conversation_id, answer, headers)
    assert status == 200
    prompt = model.prompts[-1][-1].content
    assert any(block.get("type") == "image_url" for block in prompt)


async def send_regenerate(client, conversation_id, turn_id, headers):
    from tests.support.chat import stream_turn

    return await stream_turn(
        client,
        f"/api/v1/conversations/{conversation_id}/turns/{turn_id}/regenerate",
        headers,
    )


async def test_an_edited_question_names_its_files_again(
    client, db, make_user, login, storage, scripted_model
):
    scripted_model("Một", "Hai")
    user = make_user("an@example.com")
    headers = await login(user)
    image = (
        await upload(
            client,
            storage,
            headers,
            user.personal_workspace_id,
            "a.png",
            "image/png",
            PNG,
        )
    ).json()
    conversation_id = await new_conversation(client, user, headers)
    payload = body("Ảnh gì?")
    payload["turn"]["file_ids"] = [image["id"]]
    await send(client, conversation_id, headers, payload)
    question = (await history(client, conversation_id, headers))["data"][0]["id"]

    from tests.support.chat import stream_turn

    edited = body("Ảnh này màu gì?")
    edited["turn"]["file_ids"] = [image["id"]]
    status, _ = await stream_turn(
        client,
        f"/api/v1/conversations/{conversation_id}/turns/{question}/edit",
        headers,
        {"turn": edited["turn"]},
    )
    assert status == 200
    rows = db(
        "SELECT count(*) AS n FROM chat_app.turn_files WHERE stored_file_id = %s",
        (image["id"],),
    )
    # The same upload, linked to both versions of the question.
    assert rows == [{"n": 2}]


async def test_complete_stores_the_checked_bytes_and_never_overwrites(
    client, make_user, login, storage
):
    user = make_user("an@example.com")
    headers = await login(user)
    workspace = user.personal_workspace_id
    declared = {
        "original_name": "a.png",
        "content_type": "image/png",
        "size_bytes": len(PNG),
    }
    ticket = (
        await client.post(
            f"/api/v1/workspaces/{workspace}/uploads", json=declared, headers=headers
        )
    ).json()
    url = ticket["upload"]["url"]
    complete = f"/api/v1/workspaces/{workspace}/uploads/{ticket['file_id']}/complete"
    final = f"private/workspaces/{workspace}/files/{ticket['file_id']}"
    storage.put(url, PNG, "image/png")
    assert (
        await client.post(complete, json=declared, headers=headers)
    ).status_code == 201

    # The same presigned URL again, then `complete` again: refused, and the
    # recorded object keeps the bytes its checksum describes.
    storage.put(url, PNG[:-1] + b"\x01", "image/png")
    again = await client.post(complete, json=declared, headers=headers)
    assert (again.status_code, again.json()["error"]["code"]) == (
        409,
        "upload_completed",
    )
    assert storage.keys() == {final}
    assert (
        next(body for (_, key), (body, _) in storage.objects.items() if key == final)
        == PNG
    )


async def test_unattached_files_are_cleaned_up(
    client, db, make_user, login, storage, scripted_model
):
    from datetime import timedelta

    from app.infrastructure.database.session import open_session
    from app.modules.files.cleanup import purge_unattached

    scripted_model("Đã xem")
    user = make_user("an@example.com")
    headers = await login(user)
    workspace = user.personal_workspace_id
    kept = (
        await upload(client, storage, headers, workspace, "a.png", "image/png", PNG)
    ).json()
    await upload(client, storage, headers, workspace, "b.png", "image/png", PNG)
    conversation_id = await new_conversation(client, user, headers)
    payload = body("Xem")
    payload["turn"]["file_ids"] = [kept["id"]]
    status, _ = await send(client, conversation_id, headers, payload)
    assert status == 200

    removed = await purge_unattached(
        session_factory=open_session, storage=storage, older_than=timedelta(0)
    )
    assert removed == 1
    assert {str(row["id"]) for row in db("SELECT id FROM chat_app.stored_files")} == {
        kept["id"]
    }
    assert storage.keys() == {f"private/workspaces/{workspace}/files/{kept['id']}"}


async def test_old_files_beyond_the_turn_budget_are_named_not_sent(
    client, make_user, login, storage, scripted_model, monkeypatch
):
    from app.modules.conversations import attachments

    model = scripted_model("Một", "Hai")
    monkeypatch.setattr(attachments, "MAX_TURN_FILE_BYTES", len(PNG) + 10)
    user = make_user("an@example.com")
    headers = await login(user)
    workspace = user.personal_workspace_id
    first = (
        await upload(client, storage, headers, workspace, "cũ.png", "image/png", PNG)
    ).json()
    second = (
        await upload(client, storage, headers, workspace, "mới.png", "image/png", PNG)
    ).json()
    conversation_id = await new_conversation(client, user, headers)
    payload = body("Ảnh một")
    payload["turn"]["file_ids"] = [first["id"]]
    await send(client, conversation_id, headers, payload)
    answer = (await history(client, conversation_id, headers))["data"][-1]["id"]
    payload = body("Ảnh hai", answer)
    payload["turn"]["file_ids"] = [second["id"]]
    await send(client, conversation_id, headers, payload)

    prompt = model.prompts[1]
    old_question = next(
        m for m in prompt if isinstance(m.content, list) and "Ảnh một" in str(m.content)
    )
    texts = [b.get("text", "") for b in old_question.content if isinstance(b, dict)]
    assert any("cũ.png" in text and "không gửi kèm" in text for text in texts)
    new_blocks = prompt[-1].content
    assert any(b.get("type") == "image_url" for b in new_blocks if isinstance(b, dict))


async def test_a_participant_reads_and_attaches_files_of_the_shared_chat(
    client,
    make_user,
    make_organization,
    add_member,
    assign_role,
    login,
    storage,
    scripted_model,
):
    scripted_model("ok", "đã xem")
    owner = make_user("owner@example.com")
    guest = make_user("khach@example.com")
    outsider = make_user("ngoai@example.com")
    organization_id, workspace = make_organization(owner)
    for member in (guest, outsider):
        assign_role(organization_id, add_member(organization_id, member), "member")
    owner_headers, guest_headers = await login(owner), await login(guest)
    chat = (
        await client.post(
            f"/api/v1/workspaces/{workspace}/conversations",
            json={},
            headers=owner_headers,
        )
    ).json()["id"]
    first = (
        await upload(
            client, storage, owner_headers, workspace, "a.png", "image/png", PNG
        )
    ).json()
    payload = body("Ảnh của chủ")
    payload["turn"]["file_ids"] = [first["id"]]
    assert (await send(client, chat, owner_headers, payload))[0] == 200
    shared = await client.put(
        f"/api/v1/conversations/{chat}/participants",
        json={"user_ids": [str(guest.id)]},
        headers=owner_headers,
    )
    assert shared.status_code == 200
    url = f"/api/v1/conversations/{chat}/files"

    # Sent before the invitation, and the guest downloads it.
    assert (
        await client.get(f"{url}/{first['id']}", headers=guest_headers)
    ).status_code == 200
    assert (
        await client.get(f"{url}/{first['id']}", headers=await login(outsider))
    ).status_code == 404

    # The guest attaches a file of their own; the owner downloads it.
    second = (
        await upload(
            client, storage, guest_headers, workspace, "b.png", "image/png", PNG
        )
    ).json()
    parent = (await history(client, chat, owner_headers))["data"][-1]["id"]
    reply = body("Ảnh của khách", parent)
    reply["turn"]["file_ids"] = [second["id"]]
    status, _ = await send(client, chat, guest_headers, reply)
    assert status == 200
    assert (
        await client.get(f"{url}/{second['id']}", headers=owner_headers)
    ).status_code == 200
    assert (
        await client.get(f"{url}/{second['id']}", headers=guest_headers)
    ).status_code == 200


async def test_a_participants_turn_reads_every_file_of_the_chat_only(
    client,
    make_user,
    make_organization,
    add_member,
    assign_role,
    login,
    storage,
    scripted_model,
):
    """The model of a guest's turn gets the owner's file of this chat;
    a file of another chat of the owner cannot be attached by the guest."""
    model = scripted_model("ok", "đã xem")
    owner = make_user("owner@example.com")
    guest = make_user("khach@example.com")
    organization_id, workspace = make_organization(owner)
    assign_role(organization_id, add_member(organization_id, guest), "member")
    owner_headers, guest_headers = await login(owner), await login(guest)

    async def new_chat():
        created = await client.post(
            f"/api/v1/workspaces/{workspace}/conversations",
            json={},
            headers=owner_headers,
        )
        return created.json()["id"]

    chat, other = await new_chat(), await new_chat()
    mine = (
        await upload(
            client, storage, owner_headers, workspace, "n.txt", "text/plain", NOTE
        )
    ).json()
    elsewhere = (
        await upload(
            client, storage, owner_headers, workspace, "k.png", "image/png", PNG
        )
    ).json()
    payload = body("Ghi chú của chủ")
    payload["turn"]["file_ids"] = [mine["id"]]
    assert (await send(client, chat, owner_headers, payload))[0] == 200
    payload = body("Chat khác")
    payload["turn"]["file_ids"] = [elsewhere["id"]]
    assert (await send(client, other, owner_headers, payload))[0] == 200
    await client.put(
        f"/api/v1/conversations/{chat}/participants",
        json={"user_ids": [str(guest.id)]},
        headers=owner_headers,
    )
    parent = (await history(client, chat, guest_headers))["data"][-1]["id"]

    # Another chat's file is not the guest's to attach.
    stolen = body("Lấy tệp", parent)
    stolen["turn"]["file_ids"] = [elsewhere["id"]]
    status, refused = await send(client, chat, guest_headers, stolen)
    assert status == 422 and refused["error"]["code"] == "invalid_file"

    status, _ = await send(client, chat, guest_headers, body("Tóm tắt", parent))
    assert status == 200
    assert "Doanh thu quý 3" in str(model.prompts[-1])
    assert "k.png" not in str(model.prompts[-1])


def down_for(storage, operation, key):
    """Storage that fails one operation on one object and does all the rest."""
    works = getattr(storage, operation)

    async def call(**request):
        if request["object_key"] == key:
            raise ObjectStorageError("down")
        return await works(**request)

    return call


async def test_an_upload_that_cannot_be_written_is_not_recorded(
    client, db, make_user, login, storage, monkeypatch
):
    user = make_user("an@example.com")
    headers = await login(user)
    workspace = user.personal_workspace_id
    written = []

    async def down(**request):
        written.append(request["object_key"])
        raise ObjectStorageError("down")

    with monkeypatch.context() as outage:
        outage.setattr(storage, "put_object", down)
        refused = await upload(
            client, storage, headers, workspace, "a.png", "image/png", PNG
        )
    assert (refused.status_code, len(written)) == (503, 1)
    assert db("SELECT 1 FROM chat_app.stored_files") == []
    assert storage.keys() == set()


@pytest.fixture
async def half_completed(client, make_user, login, storage, monkeypatch):
    """`complete` recorded the file, then the process died before writing the
    object under its final key."""
    user = make_user("an@example.com")
    headers = await login(user)
    declared = {
        "original_name": "a.png",
        "content_type": "image/png",
        "size_bytes": len(PNG),
    }
    uploads = f"/api/v1/workspaces/{user.personal_workspace_id}/uploads"
    ticket = (await client.post(uploads, json=declared, headers=headers)).json()
    storage.put(ticket["upload"]["url"], PNG, "image/png")

    async def killed(**_):
        raise RuntimeError("the process died here")

    with monkeypatch.context() as dying:
        dying.setattr(storage, "put_object", killed)
        dying.setattr(storage, "delete_object", killed)
        died = await client.post(
            f"{uploads}/{ticket['file_id']}/complete", json=declared, headers=headers
        )
        assert died.status_code == 500

    async def complete(content=PNG):
        storage.put(ticket["upload"]["url"], content, "image/png")
        return await client.post(
            f"{uploads}/{ticket['file_id']}/complete",
            json=declared,
            headers=headers,
        )

    return user, headers, ticket["file_id"], complete


async def test_completing_again_writes_the_object_a_crash_lost(
    client, half_completed, storage
):
    user, _, file_id, complete = half_completed
    final = f"private/workspaces/{user.personal_workspace_id}/files/{file_id}"
    assert final not in storage.keys()

    other_bytes = await complete(PNG[:-1] + b"\x01")
    assert other_bytes.json()["error"]["code"] == "upload_completed"
    assert final not in storage.keys()

    again = await complete()
    assert (again.status_code, again.json()["id"]) == (201, file_id), again.text
    assert storage.keys() == {final}
    once_more = await complete()
    assert once_more.json()["error"]["code"] == "upload_completed"


async def test_a_lost_object_stays_retriable_while_storage_is_down(
    client, db, half_completed, storage, monkeypatch
):
    user, _, file_id, complete = half_completed
    final = f"private/workspaces/{user.personal_workspace_id}/files/{file_id}"

    for operation in ("head_object", "put_object"):
        with monkeypatch.context() as outage:
            outage.setattr(storage, operation, down_for(storage, operation, final))
            assert (await complete()).status_code == 503, operation
        rows = db("SELECT 1 FROM chat_app.stored_files WHERE id = %s", (file_id,))
        assert len(rows) == 1, operation
    assert (await complete()).status_code == 201


async def test_a_file_whose_object_is_lost_does_not_fail_the_chat(
    client, half_completed, scripted_model
):
    model = scripted_model("Tôi không mở được tệp", "Tiếp")
    user, headers, file_id, _ = half_completed
    conversation_id = await new_conversation(client, user, headers)
    question = body("Xem giúp")
    question["turn"]["file_ids"] = [file_id]

    await send(client, conversation_id, headers, question)

    answer = (await history(client, conversation_id, headers))["data"][-1]
    assert answer["status"] == "completed"
    assert "a.png không đọc được" in str(model.prompts[0][-1].content)
