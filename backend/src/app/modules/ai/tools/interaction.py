"""`ask_user`: the agent stops and asks the user (docs/chat 07 §11, QD-41).

It is shaped like Claude's own question tool: up to four questions in one
card, each with a short header, two to four options (a label and what it
means) the user picks from, and a multi-select flag. The user can always type
another answer instead (the card's "Khác"), so the model never lists "Other".
A question with no options is a free-text question.
"""

from typing import Annotated, Any

from langchain_core.tools import tool
from langgraph.types import interrupt
from pydantic import Field

from app.modules.ai.tools.interrupts import Question, UserQuestion

MAX_QUESTIONS = 4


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
    response = interrupt(UserQuestion(questions=questions).model_dump())
    return answers_for_model(questions, response)
