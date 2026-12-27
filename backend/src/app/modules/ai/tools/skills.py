"""`read_skill` (S17): the instructions of a skill the system prompt lists, or
one file of it. It reads no data of the app, so it needs no permission but
its own grant `tool.read_skill`."""

from typing import Any

from langchain_core.tools import tool

from app.modules.ai.skills.loader import load_skills
from app.modules.ai.tools.registry import ToolSpec
from app.modules.ai.tools.results import ToolError

READ_SKILL = "read_skill"


@tool(parse_docstring=True)
def read_skill(name: str, file: str | None = None) -> dict[str, Any]:
    """Read a skill listed in your instructions: how to do one kind of task.

    Call it with the skill's name before starting a task the skill matches,
    then follow the `instructions`. They may point to one of the skill's
    `files`; read it by calling again with that path as `file`.

    Args:
        name: the skill's name as listed, e.g. "spreadsheet-report".
        file: a path from the skill's `files`, to read that file instead of the
            instructions.
    """
    skills = load_skills()
    skill = skills.get(name.strip().lower())
    if skill is None:
        known = ", ".join(skills) or "không có"
        raise ToolError(f"Không có hướng dẫn tên “{name}”. Các hướng dẫn có: {known}.")
    if file is None or not file.strip():
        return {
            "name": skill.name,
            "title": skill.title,
            "instructions": skill.instructions,
            "files": list(skill.files),
        }
    path = file.strip().removeprefix("./")
    if path not in skill.files:
        known = ", ".join(skill.files) or "không có"
        raise ToolError(
            f"Hướng dẫn “{skill.name}” không có tệp “{file}”. Các tệp có: {known}."
        )
    return {
        "name": skill.name,
        "title": skill.title,
        "file": path,
        "content": skill.files[path],
    }


SPECS = [ToolSpec(read_skill, available=lambda: bool(load_skills()))]
