"""What a turn stops for: a question of `ask_user`, or a tool waiting for the
user's approval.

The tools raise these; the chat stores them, shows them and hands back what
the user answered. Stored ones are read again days later, so they are checked
on the way in (`read_interrupt`), and only here is it said what counts as an
answer.
"""

import re
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, TypeAdapter, ValidationError, model_validator

from app.common.errors import fail

MAX_ANSWER_LENGTH = 4_000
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
    def _label_without_recommendation(self) -> QuestionOption:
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
    def _options_make_sense(self) -> Question:
        labels = [option.label.strip().casefold() for option in self.options]
        if len(self.options) == 1:
            raise ValueError("a question has 2 to 4 options, or none")
        if len(set(labels)) != len(labels):
            raise ValueError("the options of a question must differ")
        if self.multi_select and not self.options:
            raise ValueError("multi_select needs options")
        return self


class UserQuestion(BaseModel):
    kind: Literal["user_question"] = "user_question"
    questions: list[Question]

    def answer(self, interrupt_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        """The user's answers, one entry per question: the option labels picked
        and the text typed. An option question takes a label (one, or several
        when `multi_select`) or typed text; a question without options takes
        text."""
        details = {"interrupt_id": interrupt_id}
        given = payload.get("answers")
        if not isinstance(given, list) or len(given) != len(self.questions):
            fail(422, "invalid_answer", details=details)
        answers = []
        for question, answer in zip(self.questions, given, strict=True):
            if not isinstance(answer, dict):
                fail(422, "invalid_answer", details=details)
            selected, text = answer.get("selected") or [], answer.get("text") or ""
            if not isinstance(selected, list) or not isinstance(text, str):
                fail(422, "invalid_answer", details=details)
            labels = {option.label for option in question.options}
            if not all(isinstance(item, str) and item in labels for item in selected):
                fail(422, "invalid_answer", details=details)
            if len(set(selected)) != len(selected) or (
                len(selected) > 1 and not question.multi_select
            ):
                fail(422, "invalid_answer", details=details)
            text = text.strip()
            if len(text) > MAX_ANSWER_LENGTH:
                fail(422, "answer_too_long", details=details)
            # Typed text replaces the pick of a single choice; it may add to a
            # multiple one.
            if text and selected and not question.multi_select:
                fail(422, "invalid_answer", details=details)
            if not selected and not text:
                fail(422, "empty_answer", details=details)
            answers.append({"selected": selected, "text": text})
        return {"answers": answers}


class ToolApproval(BaseModel):
    kind: Literal["tool_approval"] = "tool_approval"
    tool_name: str
    tool_call_id: str | None = None
    arguments: dict[str, Any] = {}

    def answer(self, interrupt_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Whether the user lets the tool run."""
        if not isinstance(payload.get("approved"), bool):
            fail(422, "invalid_approval", details={"interrupt_id": interrupt_id})
        return {"approved": payload["approved"]}


type UserInterrupt = UserQuestion | ToolApproval

_STORED: TypeAdapter[UserQuestion | ToolApproval] = TypeAdapter(
    Annotated[UserQuestion | ToolApproval, Field(discriminator="kind")]
)


def read_interrupt(payload: object) -> UserInterrupt | None:
    """A stored interrupt, or None for one this version cannot read."""
    try:
        return _STORED.validate_python(payload)
    except ValidationError:
        return None
