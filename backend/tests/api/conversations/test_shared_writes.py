"""What a participant writes in a shared chat besides sending: stop, edit,
regenerate, rename, their own pin/archive/folder, and the shared current
branch (AC-5, 7, 9, 10, 25, 26, 29, 30)."""

import asyncio
from uuid import uuid7

from tests.api.conversations.test_participants import LONG, wait_for
from tests.api.conversations.test_participants import room as room  # fixture
from tests.support.chat import body, history, send, stream_turn


async def build(room):
    r = await room()
    await r.member("khach")
    await r.member("ngoai")
    await r.invite("khach")
    return r


async def folder(r, who, name):
    created = await r.client.post(
        f"/api/v1/workspaces/{r.workspace_id}/folders",
        json={"name": name},
        headers=r.headers[who],
    )
    assert created.status_code == 201, created.text
    return created.json()["id"]


async def state(r, who):
    chat = (await r.call(who, "GET")).json()
    return (
        chat["pinned_at"] is not None,
        chat["archived_at"] is not None,
        chat["folder_id"],
    )


async def test_a_participant_stops_the_owners_turn_an_outsider_cannot(
    room, scripted_model
):
    model = scripted_model(LONG, "Tiếp", word_delay=0.03)
    r = await build(room)
    running = asyncio.create_task(r.send("owner", "Đếm"))
    await wait_for(lambda: model.streamed_words >= 3)
    active = (await r.call("owner", "GET")).json()["active_assistant"]

    stop = f"/turns/{active['id']}/stop"
    assert (await r.call("ngoai", "POST", stop)).status_code == 404
    assert (await r.call("owner", "GET")).json()["active_assistant"] is not None
    stopped = await r.call("khach", "POST", stop)
    assert stopped.status_code == 200 and stopped.json()["status"] == "cancelled"
    await running
    assert (await r.call("owner", "GET")).json()["active_assistant"] is None
    status, _ = await r.send("khach", "Tiếp đi", active["id"])
    assert status == 200


async def test_edit_and_regenerate_belong_to_who_clicked(room, scripted_model):
    scripted_model("Một", "Hai", "Ba")
    r = await build(room)
    guest = r.users["khach"]
    await r.send("owner", "Câu của chủ")
    question, answer = (await r.history("owner"))["data"]

    status, _ = await stream_turn(
        r.client, r.url(f"/turns/{answer['id']}/regenerate"), r.headers["khach"]
    )
    assert status == 200
    redone = (await r.history("owner"))["data"]
    assert redone[0]["author"]["user_id"] == str(r.owner.id)
    assert redone[1]["author"]["user_id"] == str(guest.id)
    assert set(redone[1]["sibling_ids"]) == {answer["id"], redone[1]["id"]}

    status, _ = await stream_turn(
        r.client,
        r.url(f"/turns/{question['id']}/edit"),
        r.headers["khach"],
        {"turn": {"id": str(uuid7()), "text": "Câu đã sửa"}},
    )
    assert status == 200
    edited = (await r.history("owner"))["data"]
    assert edited[0]["id"] != question["id"]
    assert {t["author"]["user_id"] for t in edited} == {str(guest.id)}
    # The original keeps its author.
    old = await history(r.client, r.chat, r.headers["owner"], answer["id"])
    assert old["data"][0]["author"]["user_id"] == str(r.owner.id)
    # Moved the shared branch for the owner too.
    assert (await r.call("owner", "GET")).json()["current_turn_id"] == edited[1]["id"]


async def test_a_member_without_conversation_create_cannot_write(room, scripted_model):
    scripted_model("Một")
    r = await build(room)
    await r.member("doc", role=None)
    await r.invite("khach", "doc")
    await r.send("owner", "Hỏi")
    question, answer = (await r.history("owner"))["data"]

    checks = [
        ("POST", f"/turns/{answer['id']}/stop", None),
        ("POST", f"/turns/{answer['id']}/regenerate", None),
        (
            "POST",
            f"/turns/{question['id']}/edit",
            {"turn": {"id": str(uuid7()), "text": "Sửa"}},
        ),
        ("PATCH", "", {"title": "Đổi"}),
        ("PATCH", "", {"pinned": True}),
        ("PUT", "/current-turn", {"turn_id": question["id"]}),
    ]
    for method, suffix, payload in checks:
        response = await r.call("doc", method, suffix, json=payload)
        assert response.status_code == 403, (method, suffix, response.text)
    assert (await r.call("doc", "GET")).status_code == 200
    chat = (await r.call("owner", "GET")).json()
    assert chat["title"] != "Đổi" and chat["current_turn_id"] == answer["id"]
    assert len((await r.history("owner"))["data"]) == 2


async def test_the_title_is_shared_pin_archive_folder_are_per_person(room):
    r = await build(room)
    mine, theirs = await folder(r, "owner", "Chủ"), await folder(r, "khach", "Khách")

    renamed = await r.call("khach", "PATCH", json={"title": "Tên chung"})
    assert renamed.status_code == 200
    assert (await r.call("owner", "GET")).json()["title"] == "Tên chung"
    for payload in ({"pinned": True}, {"archived": True}, {"folder_id": theirs}):
        assert (await r.call("khach", "PATCH", json=payload)).status_code == 200
    assert await state(r, "khach") == (True, True, theirs)
    assert await state(r, "owner") == (False, False, None)
    # The owner's list shows the owner's state.
    listed = await r.client.get(
        f"/api/v1/workspaces/{r.workspace_id}/conversations",
        headers=r.headers["owner"],
    )
    (item,) = listed.json()["data"]
    assert item["pinned_at"] is None and item["folder_id"] is None

    # Only a folder of one's own.
    refused = await r.call("khach", "PATCH", json={"folder_id": mine})
    assert refused.status_code == 404
    refused = await r.call("owner", "PATCH", json={"folder_id": theirs})
    assert refused.status_code == 404

    assert (await r.call("owner", "PATCH", json={"pinned": True})).status_code == 200
    assert await state(r, "owner") == (True, False, None)
    assert await state(r, "khach") == (True, True, theirs)

    # Deleting a folder unfiles only that person's chat; flags stay.
    deleted = await r.client.delete(
        f"/api/v1/folders/{theirs}", headers=r.headers["khach"]
    )
    assert deleted.status_code == 204
    assert await state(r, "khach") == (True, True, None)
    assert (await r.call("khach", "GET")).status_code == 200


async def test_a_removed_person_comes_back_without_their_state(room):
    r = await build(room)
    await r.member("giu")
    await r.invite("khach", "giu")
    theirs = await folder(r, "khach", "Khách")
    for payload in ({"pinned": True}, {"archived": True}, {"folder_id": theirs}):
        assert (await r.call("khach", "PATCH", json=payload)).status_code == 200
    assert (await r.call("giu", "PATCH", json={"pinned": True})).status_code == 200

    await r.invite("giu")
    await r.invite("khach", "giu")
    assert await state(r, "khach") == (False, False, None)
    assert await state(r, "giu") == (True, False, None)


async def test_the_current_branch_is_one_for_everyone(room, scripted_model):
    scripted_model("Một", "Hai", "Chat khác")
    r = await build(room)
    await r.send("owner", "Hỏi")
    question, first = (await r.history("owner"))["data"]
    await stream_turn(
        r.client, r.url(f"/turns/{first['id']}/regenerate"), r.headers["owner"]
    )
    second = (await r.history("owner"))["data"][-1]
    count = r.db("SELECT count(*) AS n FROM chat_app.turns")[0]["n"]

    moved = await r.call("khach", "PUT", "/current-turn", json={"turn_id": first["id"]})
    assert moved.status_code == 200 and moved.json()["current_turn_id"] == first["id"]
    assert (await r.call("owner", "GET")).json()["current_turn_id"] == first["id"]
    assert [t["id"] for t in (await r.history("owner"))["data"]] == [
        question["id"],
        first["id"],
    ]
    moved = await r.call(
        "owner", "PUT", "/current-turn", json={"turn_id": second["id"]}
    )
    assert moved.status_code == 200
    assert (await r.call("khach", "GET")).json()["current_turn_id"] == second["id"]
    assert r.db("SELECT count(*) AS n FROM chat_app.turns")[0]["n"] == count

    # A turn of another chat, or none at all: 422 and the branch stays.
    other = await r.client.post(
        f"/api/v1/workspaces/{r.workspace_id}/conversations",
        json={},
        headers=r.headers["owner"],
    )
    other_chat = other.json()["id"]
    await send(r.client, other_chat, r.headers["owner"], body("Khác"))
    foreign = (await history(r.client, other_chat, r.headers["owner"]))["data"][-1]
    for turn_id in (foreign["id"], str(uuid7())):
        refused = await r.call(
            "khach", "PUT", "/current-turn", json={"turn_id": turn_id}
        )
        assert refused.status_code == 422
        assert refused.json()["error"]["code"] == "invalid_turn"
    assert (await r.call("owner", "GET")).json()["current_turn_id"] == second["id"]
    outsider = await r.call(
        "ngoai", "PUT", "/current-turn", json={"turn_id": first["id"]}
    )
    assert outsider.status_code == 404


async def test_only_participants_need_conversation_create(room, scripted_model):
    """DEC-20 binds participants only: an owner whose role lost
    `conversation.create` still writes in their own chat as before sharing,
    while a participant with that same role gets 403."""
    scripted_model("Một", "Hai", "Ba")
    r = await room()
    await r.member("chu")
    await r.member("khach")
    created = await r.client.post(
        f"/api/v1/workspaces/{r.workspace_id}/conversations",
        json={},
        headers=r.headers["chu"],
    )
    r.chat = created.json()["id"]
    r.headers["owner"] = r.headers["chu"]  # `invite` and `send` act as the owner
    await r.invite("khach")
    r.db(
        "DELETE FROM chat_app.role_permissions rp USING chat_app.permissions p, "
        "chat_app.organization_roles o WHERE rp.permission_id = p.id "
        "AND rp.role_id = o.id AND o.organization_id = %s AND o.role_key = 'member' "
        "AND p.resource = 'conversation' AND p.action = 'create'",
        (r.organization_id,),
    )

    status, _ = await r.send("chu", "Chủ vẫn hỏi được")
    assert status == 200
    question, answer = (await r.history("chu"))["data"]
    status, _ = await stream_turn(
        r.client, r.url(f"/turns/{answer['id']}/regenerate"), r.headers["chu"]
    )
    assert status == 200
    writes = [
        ("PATCH", "", {"title": "Tên của chủ"}),
        ("PATCH", "", {"pinned": True}),
        ("PUT", "/current-turn", {"turn_id": answer["id"]}),
        ("POST", f"/turns/{answer['id']}/stop", None),
    ]
    for method, suffix, payload in writes:
        response = await r.call("chu", method, suffix, json=payload)
        assert response.status_code == 200, (method, suffix, response.text)
        refused = await r.call("khach", method, suffix, json=payload)
        assert refused.status_code == 403, (method, suffix, refused.text)
    status, refused = await r.send("khach", "Khách không gửi được", answer["id"])
    assert status == 403 and refused["error"]["code"] == "permission_denied"
    assert (await r.call("khach", "GET")).json()["title"] == "Tên của chủ"
