"""Skill folders in code and the list in the system prompt (S17)."""

import re
from pathlib import Path

import pytest

from app.modules.ai.skills import loader as skills
from app.modules.ai.tools.catalog import TOOLS

SAMPLE = "spreadsheet-report"


@pytest.fixture
def no_skills(tmp_path, monkeypatch):
    """A code base without any skill folder."""
    monkeypatch.setattr(skills, "SKILLS_DIR", tmp_path)
    skills.load_skills.cache_clear()
    yield
    skills.load_skills.cache_clear()


def write_skill(folder: Path, text: str, **files: str) -> Path:
    folder.mkdir(parents=True)
    (folder / skills.SKILL_FILE).write_text(text, encoding="utf-8")
    for path, content in files.items():
        (folder / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / path).write_text(content, encoding="utf-8")
    return folder


def test_every_skill_in_code_is_valid():
    found = skills.load_skills()

    assert SAMPLE in found
    for skill in found.values():
        assert skill.instructions, skill.name
        assert skill.title[0].isupper() and "_" not in skill.title, skill.name
        assert skill.requires <= TOOLS.keys(), skill.name
        for path in skill.files:
            assert skill.files[path], f"{skill.name}: {path} is empty"
        # A file the instructions name must exist, or read_skill refuses it.
        for path in re.findall(r"`([\w./-]+\.md)`", skill.instructions):
            assert path in skill.files, f"{skill.name}: {path} is missing"


def test_a_skill_reads_its_front_matter_body_and_files(tmp_path):
    folder = write_skill(
        tmp_path / "tom-tat",
        "---\nname: tom-tat\ntitle: Tóm tắt\ndescription: Summarize: briefly.\n"
        "requires: create_file, get_current_time\n---\n\n# Tóm tắt\n\n"
        "Đọc `references/a.md`.\n",
        **{"references/a.md": "Nội dung A\n", "b.md": "Nội dung B"},
    )

    skill = skills.parse(folder)

    assert skill.name == "tom-tat"
    assert skill.description == "Summarize: briefly."
    assert skill.instructions == "# Tóm tắt\n\nĐọc `references/a.md`."
    assert skill.files == {"b.md": "Nội dung B", "references/a.md": "Nội dung A"}
    assert skill.requires == {"create_file", "get_current_time"}


@pytest.mark.parametrize(
    "text",
    [
        "# Không có front matter\n",
        "---\nname: sai\ntitle: Sai\ndescription: Wrong folder.\n---\nx\n",
        "---\nname: tom-tat\ndescription: No title.\n---\nx\n",
        "---\nname: tom-tat\ntitle: T\ndescription " + "\n---\nx\n",
        "---\nname: tom-tat\ntitle: T\ndescription: " + "x" * 1025 + "\n---\nx\n",
    ],
)
def test_a_broken_skill_is_refused(tmp_path, text):
    folder = write_skill(tmp_path / "tom-tat", text)

    with pytest.raises(skills.SkillError):
        skills.parse(folder)


def test_the_catalog_lists_a_skill_only_with_the_tools_it_requires():
    with_files = skills.catalog({"read_skill", "create_file"})
    without = skills.catalog({"read_skill"})

    sample = skills.load_skills()[SAMPLE]
    assert f"- {SAMPLE}: {sample.description}" in with_files
    assert "read_skill" in with_files
    assert without == ""


def test_without_skills_the_catalog_is_empty(no_skills):
    assert skills.catalog(TOOLS) == ""


def test_the_system_prompt_adds_skills_only_when_the_turn_may_read_them():
    from app.modules.ai.agents.chat import system_prompt

    assert SAMPLE in system_prompt(frozenset({"read_skill", "create_file"}))
    assert SAMPLE not in system_prompt(frozenset({"create_file"}))
