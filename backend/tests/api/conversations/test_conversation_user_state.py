"""Pin/archive/folder are per user (conversation_user_state), not on the chat."""

import asyncio


def path(workspace_id):
    return f"/api/v1/workspaces/{workspace_id}/conversations"


async def test_organize_state_is_stored_per_user_and_survives_folder_delete(
    client, make_user, login, db
):
    user = make_user("an@example.com")
    headers = await login(user)
    url = path(user.personal_workspace_id)
    other = (await client.post(url, json={"title": "Khác"}, headers=headers)).json()
    chat = (await client.post(url, json={"title": "Một"}, headers=headers)).json()
    folder = (
        await client.post(
            f"/api/v1/workspaces/{user.personal_workspace_id}/folders",
            json={"name": "Dự án"},
            headers=headers,
        )
    ).json()

    patched = await client.patch(
        f"/api/v1/conversations/{chat['id']}",
        json={"pinned": True, "archived": True, "folder_id": folder["id"]},
        headers=headers,
    )
    assert patched.status_code == 200
    body = patched.json()
    assert body["pinned_at"] and body["archived_at"]
    assert body["folder_id"] == folder["id"]

    state = db(
        "SELECT pinned_at, archived_at, folder_id "
        "FROM chat_app.conversation_user_state WHERE conversation_id = %s",
        (chat["id"],),
    )
    assert len(state) == 1 and state[0]["folder_id"] is not None
    legacy = db(
        "SELECT pinned_at, archived_at, folder_id FROM chat_app.conversations "
        "WHERE id = %s",
        (chat["id"],),
    )
    assert legacy == [{"pinned_at": None, "archived_at": None, "folder_id": None}]

    # Another chat is not touched, and the chat reads back the same.
    again = await client.get(f"/api/v1/conversations/{chat['id']}", headers=headers)
    assert again.json()["pinned_at"] == body["pinned_at"]
    untouched = await client.get(
        f"/api/v1/conversations/{other['id']}", headers=headers
    )
    assert untouched.json()["folder_id"] is None

    removed = await client.delete(f"/api/v1/folders/{folder['id']}", headers=headers)
    assert removed.status_code == 204
    after = (
        await client.get(f"/api/v1/conversations/{chat['id']}", headers=headers)
    ).json()
    assert after["folder_id"] is None
    assert after["pinned_at"] == body["pinned_at"]
    assert after["archived_at"] == body["archived_at"]

    unpinned = await client.patch(
        f"/api/v1/conversations/{chat['id']}",
        json={"pinned": False, "archived": False},
        headers=headers,
    )
    assert unpinned.json()["pinned_at"] is None
    assert unpinned.json()["archived_at"] is None


async def test_organize_change_keeps_the_chat_order_by_activity(
    client, make_user, login
):
    user = make_user("an@example.com")
    headers = await login(user)
    url = path(user.personal_workspace_id)
    first = (await client.post(url, json={"title": "Một"}, headers=headers)).json()
    second = (await client.post(url, json={"title": "Hai"}, headers=headers)).json()
    listed = (await client.get(url, headers=headers)).json()["data"]
    assert [c["id"] for c in listed] == [second["id"], first["id"]]

    # Archiving then restoring the older chat is activity: it moves up, as it
    # did when these columns were on the chat.
    chat = f"/api/v1/conversations/{first['id']}"
    for archived in (True, False):
        patched = await client.patch(chat, json={"archived": archived}, headers=headers)
        assert patched.status_code == 200
    listed = (await client.get(url, headers=headers)).json()["data"]
    assert [c["id"] for c in listed] == [first["id"], second["id"]]


async def test_opposing_patches_leave_a_state_a_sequence_could_produce(
    client, make_user, login
):
    user = make_user("an@example.com")
    headers = await login(user)
    chat = (
        await client.post(
            path(user.personal_workspace_id), json={"title": "Một"}, headers=headers
        )
    ).json()
    url = f"/api/v1/conversations/{chat['id']}"
    assert (
        await client.patch(url, json={"pinned": True}, headers=headers)
    ).status_code == 200

    unpin, pin_and_archive = await asyncio.gather(
        client.patch(url, json={"pinned": False}, headers=headers),
        client.patch(url, json={"pinned": True, "archived": True}, headers=headers),
    )
    assert unpin.status_code == pin_and_archive.status_code == 200
    final = (await client.get(url, headers=headers)).json()
    # Serial orders give: unpin, then pin+archive -> pinned and archived;
    # pin+archive, then unpin -> unpinned and archived. Never "not archived".
    assert final["archived_at"] is not None


async def test_organization_chat_state_needs_an_active_membership(
    client, make_user, make_organization, assign_role, add_member, login, db
):
    founder = make_user("owner@example.com")
    member = make_user("member@example.com")
    org, workspace = make_organization(founder)
    assign_role(org, add_member(org, member), "member")
    headers = await login(member)
    chat = (
        await client.post(path(workspace), json={"title": "Chung"}, headers=headers)
    ).json()
    url = f"/api/v1/conversations/{chat['id']}"
    patched = await client.patch(url, json={"pinned": True}, headers=headers)
    assert patched.json()["pinned_at"] is not None
    state = db(
        "SELECT organization_id FROM chat_app.conversation_user_state "
        "WHERE conversation_id = %s",
        (chat["id"],),
    )
    assert [row["organization_id"] for row in state] == [org]

    db(
        "UPDATE chat_app.organization_members SET is_active = false "
        "WHERE organization_id = %s AND user_id = %s",
        (org, member.id),
    )
    for method in ("GET", "PATCH"):
        response = await client.request(
            method,
            url,
            json={"pinned": False} if method == "PATCH" else None,
            headers=headers,
        )
        assert response.status_code == 404, method
