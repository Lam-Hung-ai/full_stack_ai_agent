"""Tach and import-linter, as configured, refuse the code they are there to
refuse. A rule that was deleted, loosened or mistyped passes silently on clean
code: here every rule meets code that breaks it."""

import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[2]
CONTRACTS = tomllib.loads((BACKEND / "importlinter.toml").read_text(encoding="utf-8"))

#: (file, code added to it, what Tach must say about it)
FOR_TACH = [
    (
        "modules/shares/service.py",
        "from app.modules.files.repository import FileRepository",
        "'app.modules.files.repository.FileRepository' is not part of the public",
    ),
    (
        "modules/shares/copies.py",
        "from app.modules.files.service import FileRepository",
        "'app.modules.files.service.FileRepository' is not part of the public",
    ),
    (
        "modules/folders/router.py",
        "from app.modules.auth.service import AuthService",
        "'app.modules.folders' cannot depend on 'app.modules.auth'",
    ),
    (
        "modules/files/schemas.py",
        "from typing import TYPE_CHECKING\n"
        "if TYPE_CHECKING:\n"
        "    from app.modules.conversations.turns import TurnService",
        "'app.modules.files' cannot depend on 'app.modules.conversations'",
    ),
    (
        "modules/llm/crypto.py",
        "def later():\n    from app.modules.ai.dependencies import RunnerDep",
        "'app.modules.llm' cannot depend on 'app.modules.ai'",
    ),
    (
        "modules/auth/letters.py",
        "from app.main import app",
        "'app.modules.auth' cannot depend on 'app.main'",
    ),
    (
        "infrastructure/email.py",
        "from app.modules.workspaces.service import WorkspaceService",
        "'app.infrastructure' cannot depend on 'app.modules.workspaces'",
    ),
    (
        "common/clock.py",
        "from app.config.settings import get_settings",
        "'app.common' cannot depend on 'app.config'",
    ),
]

#: Contract id in importlinter.toml -> (file, code that breaks it)
FOR_IMPORT_LINTER = {
    "tang-ung-dung": ("helpers.py", "X = 1"),
    "tang-module": ("modules/billing/__init__.py", ""),
    "khong-vong": (
        "modules/folders/schemas.py",
        "from app.modules.folders.service import FolderService",
    ),
    "router-chi-main": (
        "modules/workspaces/service.py",
        "from app.modules.workspaces.router import router",
    ),
    "bang-chi-repository": (
        "modules/folders/service.py",
        "from app.infrastructure.database.generated_tables import t_users",
    ),
    "repository-khong-goi-nguoc": (
        "modules/organizations/role_repository.py",
        "from app.modules.organizations.service import OrganizationService",
    ),
    "fastapi-dung-cho": ("modules/folders/service.py", "from fastapi import Depends"),
    "s3-mot-cho": ("modules/files/cleanup.py", "import boto3"),
    "common-thuan": ("common/tokens.py", "import sqlalchemy"),
    "ai-khong-lan": ("modules/folders/repository.py", "import langgraph.types"),
}


@pytest.fixture
def report(tmp_path):
    """Copy the code, add `violations` to it, and run one tool on the copy."""

    def run(command: list[str], violations: list[tuple[str, str]]) -> str:
        shutil.copytree(
            BACKEND / "src",
            tmp_path / "src",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        for config in ("tach.toml", "importlinter.toml", "pyproject.toml"):
            shutil.copy(BACKEND / config, tmp_path)
        for name, code in violations:
            path = tmp_path / "src/app" / name
            path.parent.mkdir(exist_ok=True)
            with path.open("a", encoding="utf-8") as file:
                file.write(f"\n{code}\n")
        tool = Path(sys.executable).parent / command[0]
        done = subprocess.run(
            [str(tool), *command[1:]],
            cwd=tmp_path,
            env={**os.environ, "PYTHONPATH": str(tmp_path / "src")},
            capture_output=True,
            text=True,
            check=False,
        )
        assert done.returncode == (1 if violations else 0), done.stdout + done.stderr
        return done.stdout + done.stderr

    return run


def test_tach_names_every_violation(report):
    said = report(["tach", "check"], [(name, code) for name, code, _ in FOR_TACH])
    lines = said.splitlines()
    missed = [
        name
        for name, _, expected in FOR_TACH
        if not any(f"src/app/{name}:" in line and expected in line for line in lines)
    ]
    assert missed == [], said


def test_every_import_linter_contract_can_break(report):
    names = {contract["id"]: contract["name"] for contract in CONTRACTS["contracts"]}
    assert names.keys() == FOR_IMPORT_LINTER.keys()
    said = report(
        ["lint-imports", "--no-logo", "--no-cache"], list(FOR_IMPORT_LINTER.values())
    )
    kept = [name for name in names.values() if f"{name} BROKEN" not in said]
    assert kept == [], said


@pytest.mark.parametrize("command", [["tach", "check"], ["lint-imports", "--no-cache"]])
def test_the_copy_itself_is_clean(report, command):
    # Otherwise the tests above could pass for a reason of their own.
    report(command, [])
