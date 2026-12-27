"""A chat shared with invited members: participants, reading, sending, and
what stays the owner's."""

import asyncio
from uuid import uuid7

import pytest
from langchain_core.messages import AIMessage

from tests.support.chat import body, history, send, stream_turn

LONG = " ".join(f"từ{i}" for i in range(60))
ASK = AIMessage(
    content="",
    tool_calls=[
        {
            "name": "ask_user",
            "args": {"questions": [{"question": "Phòng nào?"}]},
            "id": "call_ask",
        }
    ],
)
ORGS = "/api/v1/organizations"


class Room:
    """An organization with its owner and members, each with the `member` role
    unless said otherwise, and one chat of the owner."""

    def __init__(
        self, client, db, make_user, make_organization, add_member, assign_role, login
    ):
        self.client, self.db, self.login = client, db, login
        self._make_user, self._add_member, self._assign = (
            make_user,
            add_member,
            assign_role,
        )
        self.owner = make_user("owner@example.com", name="Chủ chat")
        self.organization_id, self.workspace_id = make_organization(self.owner)
        self.users = {}
        self.headers = {}
        self.member_ids = {}

    async def start(self):
        self.headers["owner"] = await self.login(self.owner)
        created = await self.client.post(
            f"/api/v1/workspaces/{self.workspace_id}/conversations",
            json={},
            headers=self.headers["owner"],
        )
        self.chat = created.json()["id"]
        return self

    async def member(self, key, *, role="member", **kwargs):
        user = self._make_user(f"{key}@example.com", name=f"Tên {key}", **kwargs)
        member_id = self._add_member(self.organization_id, user)
        if role:
            self._assign(self.organization_id, member_id, role)
        self.users[key] = user
        self.member_ids[key] = member_id
        self.headers[key] = await self.login(user)
        return user

    def url(self, suffix=""):
        return f"/api/v1/conversations/{self.chat}{suffix}"

    async def invite(self, *keys):
        response = await self.client.put(
            self.url("/participants"),
            json={"user_ids": [str(self.users[k].id) for k in keys]},
            headers=self.headers["owner"],
        )
        assert response.status_code == 200, response.text
        return response

    async def call(self, who, method, suffix="", **kwargs):
        return await self.client.request(
            method, self.url(suffix), headers=self.headers[who], **kwargs
        )

    async def send(self, who, text, parent=None):
        return await send(self.client, self.chat, self.headers[who], body(text, parent))

    async def history(self, who):
        return await history(self.client, self.chat, self.headers[who])


@pytest.fixture
def room(client, db, make_user, make_organization, add_member, assign_role, login):
    async def build():
        return await Room(
            client, db, make_user, make_organization, add_member, assign_role, login
        ).start()

    return build


async def wait_for(predicate, timeout=5.0):
    for _ in range(int(timeout / 0.01)):
        if predicate():
            return
        await asyncio.sleep(0.01)
    raise AssertionError("condition not met")


async def test_owner_invites_and_the_guest_reads_everything(room, scripted_model):
    scripted_model("Xin chào")
    r = await room()
    guest = await r.member("khach")
    third = await r.member("thu3")
    status, _ = await r.send("owner", "Chào")
    assert status == 200

    listed = await r.invite("khach")
    assert listed.json()["data"] == [
        {"user_id": str(r.owner.id), "display_name": "Chủ chat", "is_owner": True},
        {"user_id": str(guest.id), "display_name": "Tên khach", "is_owner": False},
    ]
    # Idempotent: the same list again adds nothing.
    await r.invite("khach")
    assert len((await r.call("khach", "GET", "/participants")).json()["data"]) == 2
    assert (
        r.db("SELECT count(*) AS n FROM chat_app.conversation_participants")[0]["n"]
        == 1
    )

    chat = (await r.call("khach", "GET")).json()
    assert (
        chat["is_owner"] is False
        and (await r.call("owner", "GET")).json()["is_owner"] is True
    )
    turns = (await r.history("khach"))["data"]
    # Sent before the invitation: still readable, authored by the owner.
    assert [t["author"]["display_name"] for t in turns] == ["Chủ chat", "Chủ chat"]
    assert turns[0]["author"]["user_id"] == str(r.owner.id)

    shared = (
        await r.client.get(
            "/api/v1/conversations/shared-with-me", headers=r.headers["khach"]
        )
    ).json()
    assert [(i["id"], i["owner"]["display_name"]) for i in shared["data"]] == [
        (r.chat, "Chủ chat")
    ]
    assert shared["pagination"]["total_items"] == 1
    for who in ("owner", "thu3"):  # the owner's own chat is not "shared with me"
        empty = await r.client.get(
            "/api/v1/conversations/shared-with-me", headers=r.headers[who]
        )
        assert empty.status_code == 200 and empty.json()["data"] == []

    # A third member of the organization is outside.
    assert third.id
    for method, suffix in [
        ("GET", ""),
        ("GET", "/turns"),
        ("GET", "/participants"),
        ("POST", "/connect"),
    ]:
        assert (await r.call("thu3", method, suffix)).status_code == 404
    status, refused = await r.send("thu3", "Cho tôi vào")
    assert status == 404 and refused["error"]["code"] == "conversation_not_found"

    cleared = await r.client.put(
        r.url("/participants"), json={"user_ids": []}, headers=r.headers["owner"]
    )
    assert cleared.status_code == 200 and len(cleared.json()["data"]) == 1
    assert (await r.call("khach", "GET")).status_code == 404
    gone = await r.client.get(
        "/api/v1/conversations/shared-with-me", headers=r.headers["khach"]
    )
    assert gone.json()["data"] == []


async def test_other_organization_is_refused(room, make_user, make_organization, login):
    r = await room()
    await r.member("khach")
    await r.invite("khach")
    stranger = make_user("la@example.com")
    make_organization(stranger)
    r.headers["la"] = await login(stranger)
    assert (await r.call("la", "GET")).status_code == 404
    assert (await r.call("la", "GET", "/participants")).status_code == 404
    assert (
        await r.call("la", "PUT", "/participants", json={"user_ids": []})
    ).status_code == 404


async def test_participants_of_a_personal_chat_and_invalid_lists(
    room, make_user, make_organization, client, login
):
    r = await room()
    guest = await r.member("khach")
    away = await r.member("roi", role="member")
    r.db(
        "UPDATE chat_app.organization_members SET is_active = false WHERE id = %s",
        (r.member_ids["roi"],),
    )
    locked = await r.member("khoa")
    r.db("UPDATE chat_app.users SET is_active = false WHERE id = %s", (locked.id,))
    stranger = make_user("la@example.com")
    make_organization(stranger)
    await r.invite("khach")

    async def put(ids, headers=None):
        return await client.put(
            r.url("/participants"),
            json={"user_ids": [str(i) for i in ids]},
            headers=headers or r.headers["owner"],
        )

    for bad in (
        [r.owner.id],
        [away.id],
        [locked.id],
        [stranger.id],
        ["0198c0de-0000-7000-8000-000000000000"],
        [guest.id, r.owner.id],
    ):
        refused = await put(bad)
        assert refused.status_code == 422, bad
        assert refused.json()["error"]["code"] == "invalid_participants"
    # Nothing changed by the failures.
    kept = (await r.call("owner", "GET", "/participants")).json()["data"]
    assert [p["user_id"] for p in kept] == [str(r.owner.id), str(guest.id)]
    # Duplicates in one request are one participant.
    assert (await put([guest.id, guest.id])).status_code == 200
    assert (
        r.db("SELECT count(*) AS n FROM chat_app.conversation_participants")[0]["n"]
        == 1
    )

    # Exactly 20 are fine, 21 are not.
    many = [(await r.member(f"p{i}")).id for i in range(21)]
    assert (await put(many[:20])).status_code == 200
    too_many = await put(many)
    assert too_many.status_code == 422
    assert too_many.json()["error"]["code"] == "invalid_participants"
    assert len((await r.call("owner", "GET", "/participants")).json()["data"]) == 21

    # A personal workspace has no members to invite.
    owner = r.owner
    personal = await client.post(
        f"/api/v1/workspaces/{owner.personal_workspace_id}/conversations",
        json={},
        headers=r.headers["owner"],
    )
    chat = personal.json()["id"]
    url = f"/api/v1/conversations/{chat}/participants"
    refused = await client.put(
        url, json={"user_ids": [str(guest.id)]}, headers=r.headers["owner"]
    )
    assert refused.status_code == 422
    assert refused.json()["error"]["code"] == "personal_workspace"
    empty = await client.put(url, json={"user_ids": []}, headers=r.headers["owner"])
    assert empty.status_code == 200 and len(empty.json()["data"]) == 1
    shown = await client.get(url, headers=r.headers["owner"])
    assert shown.status_code == 200 and len(shown.json()["data"]) == 1


async def test_a_participant_cannot_do_what_is_the_owners(room, scripted_model):
    scripted_model("Một")
    r = await room()
    await r.member("khach")
    await r.invite("khach")
    await r.send("owner", "Hỏi")

    checks = [
        ("DELETE", "", None),
        ("PUT", "/participants", {"user_ids": []}),
        ("POST", "/share", None),
        ("DELETE", "/share", None),
    ]
    for method, suffix, payload in checks:
        response = await r.call("khach", method, suffix, json=payload)
        assert response.status_code == 403, (method, suffix, response.text)
    # Nothing moved.
    assert (await r.call("owner", "GET")).status_code == 200
    assert len((await r.call("owner", "GET", "/participants")).json()["data"]) == 2
    assert (await r.call("owner", "GET", "/share")).status_code == 404
    # The owner still can.
    assert (await r.call("owner", "POST", "/share")).status_code == 200


async def test_a_participant_sends_with_their_own_name_and_the_owner_reads_it(
    room, scripted_model
):
    scripted_model("Trả lời của khách", "Trả lời của chủ")
    r = await room()
    guest = await r.member("khach")
    await r.invite("khach")
    status, events = await r.send("khach", "Tôi là khách")
    assert status == 200 and events[-1]["type"] == "RUN_FINISHED"

    turns = (await r.history("owner"))["data"]
    assert [t["role"] for t in turns] == ["user", "assistant"]
    assert {t["author"]["user_id"] for t in turns} == {str(guest.id)}
    assert turns[0]["author"]["display_name"] == "Tên khach"
    assert (
        r.db(
            "SELECT count(*) AS n FROM chat_app.turns WHERE author_user_id = %s",
            (guest.id,),
        )[0]["n"]
        == 2
    )

    # The owner's turn in the same chat has the owner as author.
    await r.send("owner", "Tôi là chủ", turns[-1]["id"])
    last = (await r.history("owner"))["data"][-2:]
    assert {t["author"]["user_id"] for t in last} == {str(r.owner.id)}
    # Old turns keep the guest.
    assert (await r.history("khach"))["data"][0]["author"]["user_id"] == str(guest.id)


async def test_a_member_without_conversation_create_reads_but_cannot_send(
    room, scripted_model
):
    scripted_model("Một")
    r = await room()
    await r.member("doc", role=None)
    await r.invite("doc")
    status, refused = await r.send("doc", "Cho tôi gửi")
    assert status == 403 and refused["error"]["code"] == "permission_denied"
    assert (await r.call("doc", "GET")).status_code == 200
    assert (await r.call("doc", "GET", "/turns")).status_code == 200
    assert r.db("SELECT count(*) AS n FROM chat_app.turns")[0]["n"] == 0


async def test_a_second_sender_gets_409_while_a_turn_runs_then_200(
    room, scripted_model
):
    model = scripted_model(LONG, "Tiếp", word_delay=0.02)
    r = await room()
    await r.member("khach")
    await r.invite("khach")
    running = asyncio.create_task(r.send("owner", "Đếm"))
    await wait_for(lambda: model.streamed_words >= 3)
    before = r.db("SELECT count(*) AS n FROM chat_app.turns")[0]["n"]
    status, refused = await r.send("khach", "Chen ngang")
    assert status == 409 and refused["error"]["code"] == "assistant_active"
    # Under the running answer itself, too: the chat is busy.
    running_id = (await r.call("owner", "GET")).json()["active_assistant"]["id"]
    status, refused = await r.send("khach", "Chen ngang", running_id)
    assert status == 409 and refused["error"]["code"] == "assistant_active"
    assert r.db("SELECT count(*) AS n FROM chat_app.turns")[0]["n"] == before
    await running
    answer = (await r.history("owner"))["data"][-1]
    status, _ = await r.send("khach", "Giờ thì được", answer["id"])
    assert status == 200


async def test_two_sends_at_once_leave_one_turn_pair(room, scripted_model):
    scripted_model("Một", "Hai", word_delay=0.01)
    r = await room()
    await r.member("khach")
    await r.invite("khach")
    results = await asyncio.gather(r.send("owner", "A"), r.send("khach", "B"))
    assert sorted(status for status, _ in results) == [200, 409]
    assert r.db("SELECT count(*) AS n FROM chat_app.turns")[0]["n"] == 2


async def test_only_the_sender_answers_a_question_the_others_see_it(
    room, scripted_model
):
    scripted_model(ASK, "Đã nhận")
    r = await room()
    guest = await r.member("khach")
    await r.invite("khach")
    status, _ = await r.send("khach", "Đặt phòng")
    assert status == 200
    waiting = (await r.history("owner"))["data"][-1]
    assert waiting["status"] == "requires_action"
    assert waiting["author"]["user_id"] == str(guest.id)
    activity = next(m for m in waiting["content"] if m["role"] == "activity")
    interrupt = activity["content"]["interrupt_id"]
    payload = {
        "resume": [
            {
                "interruptId": interrupt,
                "status": "resolved",
                "payload": {"answers": [{"text": "Phòng A"}]},
            }
        ]
    }
    url = r.url(f"/turns/{waiting['id']}/resume")
    # The owner reads the question but cannot answer it.
    status, refused = await stream_turn(r.client, url, r.headers["owner"], payload)
    assert status == 403 and refused["error"]["code"] == "not_turn_sender"
    still = (await r.history("owner"))["data"][-1]
    assert still["status"] == "requires_action"
    # The sender can.
    status, events = await stream_turn(r.client, url, r.headers["khach"], payload)
    assert status == 200 and events[-1]["type"] == "RUN_FINISHED"
    assert (await r.history("owner"))["data"][-1]["status"] == "completed"


async def test_a_turn_without_author_is_answered_by_the_owner(room, scripted_model):
    scripted_model(ASK, "Đã nhận")
    r = await room()
    await r.member("khach")
    await r.invite("khach")
    await r.send("owner", "Đặt phòng")
    waiting = (await r.history("owner"))["data"][-1]
    r.db("ALTER TABLE chat_app.turns DISABLE TRIGGER USER")
    r.db(
        "UPDATE chat_app.turns SET author_user_id = NULL WHERE conversation_id = %s",
        (r.chat,),
    )
    r.db("ALTER TABLE chat_app.turns ENABLE TRIGGER USER")
    activity = next(m for m in waiting["content"] if m["role"] == "activity")
    payload = {
        "resume": [
            {
                "interruptId": activity["content"]["interrupt_id"],
                "status": "resolved",
                "payload": {"answers": [{"text": "A"}]},
            }
        ]
    }
    url = r.url(f"/turns/{waiting['id']}/resume")
    assert (await r.history("khach"))["data"][-1]["author"]["user_id"] == str(
        r.owner.id
    )
    status, _ = await stream_turn(r.client, url, r.headers["khach"], payload)
    assert status == 403
    status, _ = await stream_turn(r.client, url, r.headers["owner"], payload)
    assert status == 200


async def test_the_guest_follows_a_running_turn_until_removed(room, scripted_model):
    model = scripted_model(LONG, word_delay=0.05)
    r = await room()
    await r.member("khach")
    await r.member("khac")
    await r.invite("khach", "khac")
    running = asyncio.create_task(r.send("owner", "Đếm"))
    await wait_for(lambda: model.streamed_words >= 3)

    async def follow(who):
        return await stream_turn(r.client, r.url("/connect"), r.headers[who])

    kept = asyncio.create_task(follow("khac"))
    removed = asyncio.create_task(follow("khach"))
    await asyncio.sleep(0.3)
    await r.invite("khac")  # drop khach
    status, events = await asyncio.wait_for(removed, 10)
    assert status == 200
    assert events[0]["type"] == "RUN_STARTED" and events[-1]["type"] == "RUN_FINISHED"
    delivered = "".join(
        e["delta"] for e in events if e["type"] == "TEXT_MESSAGE_CONTENT"
    )
    # Cut short: the turn was still running, so khach did not get it all.
    assert delivered != LONG
    assert (await r.call("khach", "GET")).status_code == 404
    assert (await r.call("khach", "POST", "/connect")).status_code == 404
    # The others are not affected, and the turn was not stopped for them.
    await running
    status, events = await asyncio.wait_for(kept, 10)
    assert status == 200
    custom = [e["value"]["status"] for e in events if e["type"] == "CUSTOM"]
    assert custom[-1] == "completed"
    assert (await r.history("owner"))["data"][-1]["status"] == "completed"


async def test_removing_a_sender_stops_their_turn_and_keeps_the_result(
    room, scripted_model
):
    model = scripted_model(LONG, word_delay=0.03)
    r = await room()
    guest = await r.member("khach")
    await r.invite("khach")
    running = asyncio.create_task(r.send("khach", "Đếm"))
    await wait_for(lambda: model.streamed_words >= 3)
    r.db(
        "INSERT INTO chat_app.conversation_user_state "
        "(conversation_id, user_id, organization_id, pinned_at) "
        "VALUES (%s, %s, %s, now())",
        (r.chat, guest.id, r.organization_id),
    )
    await r.invite()  # nobody
    status, events = await running
    assert status == 200
    assert [e["value"]["status"] for e in events if e["type"] == "CUSTOM"][
        -1
    ] == "cancelled"
    saved = (await r.history("owner"))["data"]
    assert [t["role"] for t in saved] == ["user", "assistant"]
    assert saved[-1]["status"] == "cancelled" and saved[-1]["content"]
    assert (await r.call("khach", "GET")).status_code == 404
    # The pin/archive/folder state of the removed member is gone with them.
    assert (
        r.db("SELECT count(*) AS n FROM chat_app.conversation_user_state")[0]["n"] == 0
    )
    # The chat takes the next question.
    status, _ = await r.send("owner", "Tiếp", saved[-1]["id"])
    assert status == 200


async def test_removing_one_member_leaves_the_other_senders_turn(room, scripted_model):
    model = scripted_model(LONG, word_delay=0.03)
    r = await room()
    await r.member("khach")
    keeper = await r.member("giu")
    await r.invite("khach", "giu")
    running = asyncio.create_task(r.send("giu", "Đếm"))
    await wait_for(lambda: model.streamed_words >= 3)
    await r.invite("giu")  # drops khach, who sent nothing
    _, events = await running
    assert [e["value"]["status"] for e in events if e["type"] == "CUSTOM"][
        -1
    ] == "completed"
    assert (await r.history("owner"))["data"][-1]["author"]["user_id"] == str(keeper.id)


async def test_remove_and_send_at_once_end_in_one_of_two_states(room, scripted_model):
    scripted_model("Một", word_delay=0.05)
    r = await room()
    guest = await r.member("khach")
    await r.member("giu")
    await r.invite("khach", "giu")
    send_task = asyncio.create_task(r.send("khach", "Gửi"))
    await r.invite("giu")
    status, _ = await send_task
    assert status in (200, 404)
    assert (await r.call("khach", "GET")).status_code == 404
    active = r.db(
        "SELECT count(*) AS n FROM chat_app.turns WHERE author_user_id = %s "
        "AND status IN ('pending', 'running', 'requires_action')",
        (guest.id,),
    )
    assert active[0]["n"] == 0
    if status == 404:
        assert r.db("SELECT count(*) AS n FROM chat_app.turns")[0]["n"] == 0
    assert (await r.call("giu", "GET")).status_code == 200


@pytest.mark.parametrize("how", ["leave", "remove"])
async def test_a_participant_who_leaves_loses_the_chat_and_their_turn(
    room, scripted_model, how
):
    model = scripted_model(LONG, word_delay=0.03)
    r = await room()
    await r.member("khach")
    await r.member("giu")
    await r.invite("khach", "giu")
    running = asyncio.create_task(r.send("khach", "Đếm"))
    await wait_for(lambda: model.streamed_words >= 3)
    member_id = r.member_ids["khach"]
    if how == "leave":
        gone = await r.client.post(
            f"{ORGS}/{r.organization_id}/leave", headers=r.headers["khach"]
        )
    else:
        gone = await r.client.delete(
            f"{ORGS}/{r.organization_id}/members/{member_id}",
            headers=r.headers["owner"],
        )
    assert gone.status_code in (200, 204), gone.text
    _, events = await running
    assert [e["value"]["status"] for e in events if e["type"] == "CUSTOM"][
        -1
    ] == "cancelled"
    assert (await r.call("khach", "GET")).status_code == 404
    parts = (await r.call("owner", "GET", "/participants")).json()["data"]
    assert [p["display_name"] for p in parts] == ["Chủ chat", "Tên giu"]
    assert (await r.call("giu", "GET")).status_code == 200


@pytest.mark.parametrize("how", ["delete", "leave", "remove"])
async def test_the_guests_lose_the_chat_when_its_owner_goes(room, scripted_model, how):
    model = scripted_model(LONG, word_delay=0.03)
    r = await room()
    guest = await r.member("khach")
    admin = await r.member("quantri", role="owner")
    await r.invite("khach")
    running = asyncio.create_task(r.send("khach", "Đếm"))
    await wait_for(lambda: model.streamed_words >= 3)
    if how == "delete":
        gone = await r.call("owner", "DELETE")
    elif how == "leave":
        gone = await r.client.post(
            f"{ORGS}/{r.organization_id}/leave", headers=r.headers["owner"]
        )
    else:
        owner_member = r.db(
            "SELECT id FROM chat_app.organization_members WHERE user_id = %s",
            (r.owner.id,),
        )[0]["id"]
        gone = await r.client.delete(
            f"{ORGS}/{r.organization_id}/members/{owner_member}",
            headers=r.headers["quantri"],
        )
    assert gone.status_code in (200, 204), gone.text
    _, events = await running
    assert [e["value"]["status"] for e in events if e["type"] == "CUSTOM"][
        -1
    ] == "cancelled"
    assert guest.id and admin.id
    assert (await r.call("khach", "GET")).status_code == 404
    assert (await r.call("khach", "GET", "/turns")).status_code == 404
    shared = await r.client.get(
        "/api/v1/conversations/shared-with-me", headers=r.headers["khach"]
    )
    assert shared.json()["data"] == []
    assert (
        r.db("SELECT count(*) AS n FROM chat_app.conversation_participants")[0]["n"]
        == 0
    )


async def test_a_closed_organization_lists_no_shared_chat(room):
    r = await room()
    await r.member("khach")
    await r.invite("khach")
    r.db(
        "UPDATE chat_app.organizations SET is_active = false WHERE id = %s",
        (r.organization_id,),
    )
    shared = await r.client.get(
        "/api/v1/conversations/shared-with-me", headers=r.headers["khach"]
    )
    assert shared.json()["data"] == []


async def test_the_guest_reads_every_branch_of_the_tree(room, scripted_model):
    scripted_model("Một", "Hai")
    r = await room()
    await r.member("khach")
    await r.send("owner", "Câu hỏi")
    question, answer = (await r.history("owner"))["data"]
    edited = await stream_turn(
        r.client,
        r.url(f"/turns/{question['id']}/edit"),
        r.headers["owner"],
        {"turn": {"id": str(uuid7()), "text": "Câu hỏi sửa"}},
    )
    assert edited[0] == 200
    await r.invite("khach")

    current = await r.history("khach")
    assert len(current["data"]) == 2
    first = current["data"][0]
    assert len(first["sibling_ids"]) == 2 and question["id"] in first["sibling_ids"]
    other = await history(
        r.client, r.chat, r.headers["khach"], from_turn_id=question["id"]
    )
    assert [t["author"]["display_name"] for t in other["data"]] == ["Chủ chat"] * 2
    assert other["data"][0]["id"] == question["id"]
    assert answer["id"] in {t["id"] for t in other["data"]}


async def test_a_turn_runs_with_the_tools_of_who_sent_it(room, scripted_model):
    model = scripted_model("Của khách", "Của chủ")
    r = await room()
    await r.member("khach")
    await r.invite("khach")
    # The owner's role grants the clock; the member role loses it.
    r.db(
        "DELETE FROM chat_app.role_permissions rp USING chat_app.permissions p, "
        "chat_app.organization_roles o WHERE rp.permission_id = p.id "
        "AND rp.role_id = o.id AND o.organization_id = %s AND o.role_key = 'member' "
        "AND p.resource = 'tool' AND p.action = 'get_current_time'",
        (r.organization_id,),
    )
    status, _ = await r.send("khach", "Giờ?")
    assert status == 200
    answer = (await r.history("khach"))["data"][-1]
    status, _ = await r.send("owner", "Giờ nữa?", answer["id"])
    assert status == 200
    guest_tools, owner_tools = model.bound_tools
    assert "get_current_time" not in guest_tools
    assert "get_current_time" in owner_tools


async def test_owner_lists_who_can_be_invited_without_member_manage(room):
    """The share dialog's list: active members of the organization, the owner
    not included. A chat owner with only the `member` role (no `member.manage`)
    can read it; a participant gets 403 and anyone else 404."""
    r = await room()
    await r.member("hoa")
    await r.member("lan")
    gone = await r.member("gone")
    r.db("UPDATE chat_app.users SET is_active = false WHERE id = %s", (gone.id,))
    created = await r.client.post(
        f"/api/v1/workspaces/{r.workspace_id}/conversations",
        json={},
        headers=r.headers["hoa"],
    )
    assert created.status_code == 201, created.text
    chat = created.json()["id"]
    url = f"/api/v1/conversations/{chat}/participant-candidates"

    listed = await r.client.get(url, headers=r.headers["hoa"])
    assert listed.status_code == 200, listed.text
    names = [row["display_name"] for row in listed.json()["data"]]
    assert "Tên lan" in names and "Chủ chat" in names
    assert "Tên hoa" not in names and "Tên gone" not in names

    invited = await r.client.put(
        f"/api/v1/conversations/{chat}/participants",
        json={"user_ids": [str(r.users["lan"].id)]},
        headers=r.headers["hoa"],
    )
    assert invited.status_code == 200, invited.text
    assert (await r.client.get(url, headers=r.headers["lan"])).status_code == 403
    await r.member("stranger")
    assert (await r.client.get(url, headers=r.headers["stranger"])).status_code == 404
