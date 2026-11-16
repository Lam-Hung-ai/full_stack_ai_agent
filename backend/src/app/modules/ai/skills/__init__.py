"""Skills of the chat agent (docs/chat_development/skill.md, S17).

A skill is know-how for one kind of task that the agent reads only when a
question needs it, so the system prompt stays short. Each skill is a folder
`skills/<name>/` holding `SKILL.md`: front matter (`name`, `title`,
`description`, optional `requires`) then the instructions, and optional
Markdown files under the folder (`references/…`) the instructions point to.

The system prompt lists the name and description of every skill whose
`requires` tools the turn has (`catalog`);
the `read_skill` tool hands the model the instructions and the files. A skill
grants nothing: the agent still has only the tools the member may use.
"""

import re
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from functools import cache
from pathlib import Path

SKILLS_DIR = Path(__file__).parent
SKILL_FILE = "SKILL.md"

#: A skill's name: lowercase words joined by hyphens, the folder's name.
_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_FRONT_MATTER = re.compile(r"\A---\n(?P<head>.*?)\n---\n(?P<body>.*)\Z", re.DOTALL)
#: Longest description: the prompt lists them all on every turn.
MAX_DESCRIPTION = 1024


@dataclass(frozen=True)
class Skill:
    #: What the model passes to `read_skill`.
    name: str
    #: Vietnamese, shown on the step line of the chat.
    title: str
    #: When to use it, for the model; listed in the system prompt.
    description: str
    #: The body of `SKILL.md`.
    instructions: str
    #: The other Markdown files of the folder, by their path in it
    #: ("references/layout.md").
    files: Mapping[str, str]
    #: Tools the skill works with ("create_file"): a turn without all of them
    #: is not told about it. Front matter `requires: a, b`.
    requires: frozenset[str] = frozenset()


class SkillError(RuntimeError):
    """A skill folder that does not hold a valid skill (a bug to fix in code)."""


def parse(folder: Path) -> Skill:
    """The skill in `folder`, checked."""
    text = (folder / SKILL_FILE).read_text(encoding="utf-8")
    match = _FRONT_MATTER.match(text.replace("\r\n", "\n"))
    if match is None:
        raise SkillError(f"{folder.name}: {SKILL_FILE} needs front matter")
    head: dict[str, str] = {}
    for line in match["head"].splitlines():
        key, colon, value = line.partition(":")
        if not colon:
            raise SkillError(f"{folder.name}: front matter line {line!r}")
        head[key.strip()] = value.strip()
    missing = [key for key in ("name", "title", "description") if not head.get(key)]
    if missing:
        raise SkillError(f"{folder.name}: front matter lacks {missing}")
    if head["name"] != folder.name or not _NAME.fullmatch(head["name"]):
        raise SkillError(f"{folder.name}: name must be the folder's, a-z0-9 and -")
    if len(head["description"]) > MAX_DESCRIPTION:
        raise SkillError(f"{folder.name}: description over {MAX_DESCRIPTION}")
    files = {
        path.relative_to(folder).as_posix(): path.read_text(encoding="utf-8").strip()
        for path in sorted(folder.rglob("*.md"))
        if path.name != SKILL_FILE or path.parent != folder
    }
    return Skill(
        name=head["name"],
        title=head["title"],
        description=head["description"],
        instructions=match["body"].strip(),
        files=files,
        requires=frozenset(
            name.strip() for name in head.get("requires", "").split(",") if name.strip()
        ),
    )


@cache
def load_skills() -> dict[str, Skill]:
    """Every skill under `SKILLS_DIR`, by name; read once per process."""
    folders = sorted(
        path for path in SKILLS_DIR.iterdir() if (path / SKILL_FILE).is_file()
    )
    return {skill.name: skill for skill in map(parse, folders)}


def catalog(tool_names: Collection[str]) -> str:
    """The system prompt's part about skills: how to use them and the list of
    those a turn with `tool_names` can follow; empty when there is none."""
    offered = set(tool_names)
    skills = {
        name: skill
        for name, skill in load_skills().items()
        if skill.requires <= offered
    }
    if not skills:
        return ""
    lines = "\n".join(f"- {s.name}: {s.description}" for s in skills.values())
    return (
        "Skills are instructions for one kind of task. When the user's request "
        "matches a skill below, call read_skill with its name before you start "
        "and follow what it says; read a file it points to with read_skill and "
        "that file's path. A skill already read earlier in the conversation "
        "need not be read again. A skill only "
        "explains how to do the task: it gives you no tool or data you do not "
        "already have.\n\n"
        f"{lines}"
    )
