"""A turn nobody runs any more (its process died) that a removed or departed
member sent is cancelled in place, and the member's own and the others' rows
stay as they are (AC-14, AC-15)."""

import pytest

from tests.api.conversations.test_participants import ORGS, Room


@pytest.fixture
def room(client, db, make_user, make_organization, add_member, assign_role, login):
    async def build():
        return await Room(
            client, db, make_user, make_organization, add_member, assign_role, login
        ).start()

    return build


def orphan_turn(r, author):
    """A user turn and an unfinished assistant row the given user sent."""
    columns = "conversation_id, parent_turn_id, role, status, content, author_user_id"
    (question,) = r.db(
        f"INSERT INTO chat_app.turns ({columns}) VALUES "
        "(%s, NULL, 'user', 'completed', "
        '\'[{"id": "m1", "role": "user", "content": "hi"}]\', %s) '
        "RETURNING id",
        (r.chat, author.id),
    )
    (answer,) = r.db(
        f"INSERT INTO chat_app.turns ({columns}) VALUES "
        "(%s, %s, 'assistant', 'pending', '[]', %s) RETURNING id",
        (r.chat, question["id"], author.id),
    )
    return answer["id"]


def status_of(r, turn_id):
    return r.db("SELECT status FROM chat_app.turns WHERE id = %s", (turn_id,))[0][
        "status"
    ]


async def test_removing_a_participant_cancels_the_turn_they_sent(room):
    r = await room()
    guest = await r.member("khach")
    await r.invite("khach")
    answer = orphan_turn(r, guest)
    await r.invite()
    assert status_of(r, answer) == "cancelled"


async def test_removing_another_participant_leaves_the_turn(room):
    r = await room()
    await r.member("khach")
    keeper = await r.member("giu")
    await r.invite("khach", "giu")
    answer = orphan_turn(r, keeper)
    await r.invite("giu")
    assert status_of(r, answer) == "pending"


async def test_a_member_who_leaves_has_the_turns_they_sent_cancelled(room):
    r = await room()
    guest = await r.member("khach")
    await r.invite("khach")
    answer = orphan_turn(r, guest)
    left = await r.client.post(
        f"{ORGS}/{r.organization_id}/leave", headers=r.headers["khach"]
    )
    assert left.status_code == 204
    assert status_of(r, answer) == "cancelled"
