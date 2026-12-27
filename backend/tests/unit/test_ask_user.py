"""The shape of `ask_user` the model fills in (QD-47).

Imports sit in the tests: importing the tools at collection time would load
`app.infrastructure.database.session` before the `pg` fixture of the DB tests."""

import pytest
from pydantic import ValidationError


def options(*labels):
    return [{"label": label} for label in labels]


def test_options_come_in_twos_to_fours_or_not_at_all():
    from app.modules.ai.tools.interaction import Question

    assert Question(question="Tên?").options == []
    assert (
        len(Question(question="Nào?", options=options("A", "B", "C", "D")).options) == 4
    )
    for bad in (options("A"), options("A", "B", "C", "D", "E"), options("A", "a")):
        with pytest.raises(ValidationError):
            Question(question="Nào?", options=bad)
    with pytest.raises(ValidationError):
        Question(question="Nào?", multi_select=True)


def test_a_recommendation_is_a_flag_not_part_of_the_label():
    from app.modules.ai.tools.interaction import Question

    asked = Question(
        question="Nào?",
        options=[{"label": "Python", "recommended": True}, {"label": "Go"}],
    )
    assert [(o.label, o.recommended) for o in asked.options] == [
        ("Python", True),
        ("Go", False),
    ]


@pytest.mark.parametrize(
    "written", ["Python (Đề xuất)", "Python (đề xuất)", "Python [Recommended]"]
)
def test_a_mark_written_into_the_label_moves_to_the_flag(written):
    """Models wrote the mark into the label, and it came back as the answer."""
    from app.modules.ai.tools.interaction import Question

    asked = Question(question="Nào?", options=options(written, "Go"))
    assert [(o.label, o.recommended) for o in asked.options] == [
        ("Python", True),
        ("Go", False),
    ]
    # What the screen shows and the model reads back is the clean label.
    assert asked.model_dump()["options"][0]["label"] == "Python"


def test_a_marked_label_and_its_plain_twin_are_one_choice():
    from app.modules.ai.tools.interaction import Question

    with pytest.raises(ValidationError):
        Question(question="Nào?", options=options("Python (Đề xuất)", "Python"))


def test_a_label_that_is_only_the_mark_is_kept():
    from app.modules.ai.tools.interaction import Question

    asked = Question(question="Nào?", options=options("(Đề xuất)", "Go"))
    assert asked.options[0].label == "(Đề xuất)"


def test_one_to_four_questions_a_call():
    from app.modules.ai.tools.interaction import ask_user

    schema = ask_user.args["questions"]
    assert (schema["minItems"], schema["maxItems"]) == (1, 4)


def test_the_model_reads_the_picks_and_the_typed_text():
    from app.modules.ai.tools.interaction import Question, answers_for_model

    asked = [
        Question(question="Vị trí?", options=options("Kế toán", "Nhân sự")),
        Question(question="Tên?"),
    ]
    response = {
        "answers": [
            {"selected": ["Kế toán"], "text": ""},
            {"selected": [], "text": "An"},
        ]
    }
    assert answers_for_model(asked, response) == {
        "answers": [
            {"question": "Vị trí?", "selected": ["Kế toán"], "typed": None},
            {"question": "Tên?", "selected": [], "typed": "An"},
        ]
    }
