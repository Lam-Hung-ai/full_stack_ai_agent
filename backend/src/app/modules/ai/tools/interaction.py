"""`ask_user`: the agent stops and asks the user (docs/chat 07 §11, QD-41).

It is shaped like Claude's own question tool: up to four questions in one
card, each with a short header, two to four options (a label and what it
means) the user picks from, and a multi-select flag. The user can always type
another answer instead (the card's "Khác"), so the model never lists "Other".
A question with no options is a free-text question.
"""

import re
from typing import Annotated, Any

from langchain_core.tools import tool
from langgraph.types import interrupt
from pydantic import BaseModel, Field, model_validator

MAX_QUESTIONS = 4
MAX_OPTIONS = 4
#: A recommendation written into a label: "(Đề xuất)", "(Recommended)".
_RECOMMENDED_SUFFIX = re.compile(r"\s*[(\[]\s*(đề xuất|recommended)\s*[)\]]\s*$", re.I)


class QuestionOption(BaseModel):
    label: str = Field(
        min_length=1,
        max_length=80,
        description="What the user picks: 1-5 words, e.g. 'Kế toán trưởng'.",
    )
    description: str = Field(
        default="",
        max_length=240,
        description="One short line on what this choice means or leads to.",
    )
    recommended: bool = Field(
        default=False,
        description=(
            "True on the choice you recommend; the screen marks it. Never "
            "write 'recommended' or '(Đề xuất)' in the label."
        ),
    )

    @model_validator(mode="after")
    def _label_without_recommendation(self) -> "QuestionOption":
        # Models used to write the mark into the label ("Python (Đề xuất)"),
        # which then came back as the user's answer. Keep the label clean.
        clean = _RECOMMENDED_SUFFIX.sub("", self.label).strip()
        if clean != self.label:
            self.label = clean or self.label
            self.recommended = True
        return self


class Question(BaseModel):
    question: str = Field(
        min_length=1,
        max_length=400,
        description="The whole question, ending with a question mark.",
    )
    header: str = Field(
        default="",
        max_length=24,
        description="A tag of one or two words naming the topic, e.g. 'Vị trí'.",
    )
    options: list[QuestionOption] = Field(
        default_factory=list,
        max_length=MAX_OPTIONS,
        description=(
            "2 to 4 distinct choices; leave empty for a free-text answer "
            "(a name, a date, a number). Put the one you recommend first and "
            "set `recommended` on it."
        ),
    )
    multi_select: bool = Field(
        default=False,
        description="True when more than one option can be right together.",
    )

    @model_validator(mode="after")
    def _options_make_sense(self) -> "Question":
        labels = [option.label.strip().casefold() for option in self.options]
        if len(self.options) == 1:
            raise ValueError("a question has 2 to 4 options, or none")
        if len(set(labels)) != len(labels):
            raise ValueError("the options of a question must differ")
        if self.multi_select and not self.options:
            raise ValueError("multi_select needs options")
        return self


def answers_for_model(
    questions: list[Question], response: dict[str, Any]
) -> dict[str, Any]:
    """What the model reads back: each question with the labels the user
    picked and the text they typed instead of, or besides, the options."""
    answers = response["answers"]
    return {
        "answers": [
            {
                "question": question.question,
                "selected": answer["selected"],
                "typed": answer["text"] or None,
            }
            for question, answer in zip(questions, answers, strict=True)
        ]
    }


@tool(parse_docstring=True)
def ask_user(
    questions: Annotated[list[Question], Field(min_length=1, max_length=MAX_QUESTIONS)],
) -> dict[str, Any]:
    """Ask the user one to four questions and wait for the answers.

    Use it when you cannot go on without something only the user knows or
    chooses, and a wrong guess would waste their time: which of several
    records they mean, which way to do the task, a missing detail the request
    needs. Do not use it to ask for permission or to confirm what the request
    already says, and do not put a question in the text of your answer.

    Ask everything you need in one call, not several in a row. Prefer options
    when the choices are known (the records a search found, the ways to do
    it); give each a short label and one line of description, and put the one
    you recommend first. The user can always type another answer, so never
    add an 'Other' option. Use multi_select when several options can hold
    together. Leave options empty only when the answer is free text.

    The result lists, for each question, the labels the user picked
    (`selected`) and what they typed (`typed`).

    Args:
        questions: 1 to 4 questions, in the order to ask them.
    """
    response = interrupt(
        {
            "kind": "user_question",
            "questions": [question.model_dump() for question in questions],
        }
    )
    return answers_for_model(questions, response)
