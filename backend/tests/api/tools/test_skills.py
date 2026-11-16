"""`read_skill` run the way a turn runs it (S17)."""

import pytest
from langchain_core.messages import SystemMessage

from app.modules.ai.tools.results import ToolError

SAMPLE = "spreadsheet-report"
LAYOUT = "references/layout.md"


async def test_read_skill_gives_the_instructions_then_a_file(
    make_user, login, call_tool
):
    user = make_user("an@example.com")
    headers = await login(user)

    skill = await call_tool("read_skill", {"name": SAMPLE}, user=user, headers=headers)
    assert skill["title"] == "Lập bảng tính"
    assert LAYOUT in skill["files"]
    assert "create_file" in skill["instructions"]

    file = await call_tool(
        "read_skill",
        {"name": SAMPLE, "file": f"./{LAYOUT}"},
        user=user,
        headers=headers,
    )
    assert file["file"] == LAYOUT
    assert "# Layout" in file["content"]


@pytest.mark.parametrize(
    ("args", "said"),
    [
        ({"name": "khong-co"}, "Không có hướng dẫn tên “khong-co”"),
        ({"name": SAMPLE, "file": "../tools/skills.py"}, "không có tệp"),
    ],
)
async def test_a_wrong_name_or_file_is_refused_with_what_exists(
    make_user, login, call_tool, args, said
):
    user = make_user("an@example.com")

    with pytest.raises(ToolError) as refused:
        await call_tool("read_skill", args, user=user, headers=await login(user))
    assert said in str(refused.value)
    assert SAMPLE in str(refused.value) or LAYOUT in str(refused.value)


async def test_the_turn_lists_the_skills_it_may_read(
    client, make_user, login, scripted_model
):
    from tests.support.chat import body, new_conversation, send

    model = scripted_model("Chào")
    user = make_user("an@example.com")
    headers = await login(user)
    conversation_id = await new_conversation(client, user, headers)

    await send(client, conversation_id, headers, body("Chào"))

    (system,) = [m for m in model.prompts[0] if isinstance(m, SystemMessage)]
    assert f"- {SAMPLE}:" in str(system.content)
    assert "read_skill" in model.bound_tools[0]
