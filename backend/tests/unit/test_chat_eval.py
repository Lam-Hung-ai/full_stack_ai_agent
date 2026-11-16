"""Scoring of the sample questions (S20)."""

import json

from app.tools.chat_eval import QUESTIONS, score


def call(name, args=None, result=""):
    return {"name": name, "args": args or {}, "error": False, "result": result}


def test_expected_tools_arguments_and_answer():
    question = {
        "expect": {
            "tools": ["create_file"],
            "args": {"create_file": {"format": "xlsx"}},
            "answer": ["bảng"],
        }
    }
    calls = [call("read_skill"), call("create_file", {"format": "xlsx", "name": "A"})]
    assert score(question, calls, "Đã lập bảng.") == []
    assert score(question, [call("create_file", {"format": "csv"})], "x") == [
        "create_file args ≠ {'format': 'xlsx'}",
        "answer lacks /bảng/",
    ]


def test_no_tool_expected_and_neutral_tools():
    question = {"expect": {"tools": []}}
    assert score(question, [call("ask_user")], "Bạn cần gì?") == []
    assert score(question, [call("get_current_time")], "x") == [
        "no tool expected, called ['get_current_time']"
    ]


def test_a_link_no_tool_gave_is_invented():
    calls = [
        call("search_web", result=json.dumps({"items": [{"url": "https://a.vn/x"}]}))
    ]
    answer = "Theo [a.vn](https://a.vn/x/) và [b.vn](https://b.vn/y)."
    assert score({"expect": {}}, calls, answer) == ["invented link https://b.vn/y"]


def test_the_questions_file_is_well_formed():
    spec = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    ids = [q["id"] for q in spec["questions"]]
    assert len(ids) == len(set(ids))
    for question in spec["questions"]:
        assert question["role"] in spec["accounts"]
        for name in question.get("files", []):
            assert (QUESTIONS.parent / "chat_eval_files" / name).is_file(), name
