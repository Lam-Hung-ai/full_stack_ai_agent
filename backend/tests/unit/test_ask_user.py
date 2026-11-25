"""The shape of `ask_user` the model fills in (QD-47).

Imports sit in the tests: importing the tools at collection time would load
`app.database.session` before the `pg` fixture of the DB tests."""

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
