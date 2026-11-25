from typing import Literal
from uuid import UUID

import pytest
from ag_ui.core import ResumeEntry

from app.common.exceptions.handlers import DomainError
from app.modules.conversations import interactions

ASKED = {
    "kind": "user_question",
    "questions": [
        {
            "question": "Vị trí nào?",
            "header": "Vị trí",
            "options": [
                {"label": "Kế toán", "description": ""},
                {"label": "Nhân sự", "description": ""},
            ],
            "multi_select": False,
        },
        {
            "question": "Gửi qua kênh nào?",
            "header": "Kênh",
            "options": [
                {"label": "Email", "description": ""},
                {"label": "Zalo", "description": ""},
            ],
            "multi_select": True,
        },
        {
            "question": "Tên ứng viên?",
            "header": "",
            "options": [],
            "multi_select": False,
        },
    ],
}
PENDING = {
    "action_id": "a1",
    "interrupts": [
        {"interrupt_id": "i1", "payload": ASKED},
        {
            "interrupt_id": "i2",
            "payload": {"kind": "tool_approval", "tool_name": "clock"},
        },
    ],
}


def entry(
    interrupt_id: str,
    payload: dict,
    status: Literal["resolved", "cancelled"] = "resolved",
) -> ResumeEntry:
    return ResumeEntry(interrupt_id=interrupt_id, status=status, payload=payload)


ANSWERS = {
    "answers": [
        {"selected": ["Kế toán"]},
        {"selected": ["Email", "Zalo"], "text": " SMS "},
        {"text": " An "},
    ]
}


def code(entries):
    with pytest.raises(DomainError) as caught:
        interactions.validate_answers(PENDING, entries)
    return caught.value.code


def test_every_waiting_interrupt_needs_a_valid_answer():
    values = interactions.validate_answers(
        PENDING, [entry("i1", ANSWERS), entry("i2", {"approved": True})]
    )
    assert values == {
        "i1": {
            "answers": [
                {"selected": ["Kế toán"], "text": ""},
                {"selected": ["Email", "Zalo"], "text": "SMS"},
                {"selected": [], "text": "An"},
            ]
        },
        "i2": {"approved": True},
    }
    assert interactions.approved_tools(PENDING, values) == {"clock"}

    assert code([entry("i1", ANSWERS)]) == "resume_incomplete"
    assert code([entry("i1", ANSWERS), entry("i9", {})]) == "stale_interrupt"
    assert code([entry("i1", ANSWERS), entry("i2", {"approved": "yes"})]) == (
        "invalid_approval"
    )
    assert code([entry("i1", {}, "cancelled"), entry("i2", {"approved": True})]) == (
        "invalid_resume"
    )


def test_activities_follow_the_action():
    activities = interactions.waiting_activities(PENDING)
    assert [a["content"]["status"] for a in activities] == ["waiting", "waiting"]
    assert activities[1]["content"]["tool_name"] == "clock"
    answered = interactions.resolve_activities(
        activities,
        PENDING,
        status="answered",
        values={"i1": {"answers": []}, "i2": {"approved": False}},
        actor_id=UUID(int=1),
    )
    assert answered[0]["content"]["actor_id"] == str(UUID(int=1))
    assert [a["content"]["response"] for a in answered] == [
        {"answers": []},
        {"approved": False},
    ]
    metadata = interactions.resolved_metadata(
        {"pending_action": PENDING}, PENDING, status="cancelled"
    )
    assert "pending_action" not in metadata
    assert metadata["actions"] == [{"action_id": "a1", "status": "cancelled"}]


def answer_code(answers):
    return code([entry("i1", {"answers": answers}), entry("i2", {"approved": True})])


def test_an_answer_must_fit_its_question():
    ok = {"selected": ["Kế toán"]}
    other = [{"selected": ["Email"]}, {"text": "An"}]
    assert answer_code([ok, *other[:1]]) == "invalid_answer"  # too few answers
    assert answer_code([{"selected": ["Giám đốc"]}, *other]) == "invalid_answer"
    assert answer_code([{"selected": ["Kế toán", "Nhân sự"]}, *other]) == (
        "invalid_answer"
    )  # one choice only
    assert answer_code([{"selected": ["Kế toán"], "text": "khác"}, *other]) == (
        "invalid_answer"
    )  # typed text replaces a single pick
    assert answer_code([{"selected": ["Kế toán", "Kế toán"]}, *other]) == (
        "invalid_answer"
    )
    assert answer_code([{}, *other]) == "empty_answer"
    assert answer_code([ok, {"selected": ["Email"]}, {"selected": ["An"]}]) == (
        "invalid_answer"
    )  # a free-text question has no options
    assert answer_code([ok, {"selected": ["Email"]}, {"text": "x" * 4001}]) == (
        "answer_too_long"
    )
    assert code([entry("i1", {"answer": "CSV"}), entry("i2", {"approved": True})]) == (
        "invalid_answer"
    )
