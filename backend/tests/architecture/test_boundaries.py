"""What Tach and import-linter let through (docs/backend_refactor/06)."""

import ast
import re
import tomllib
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
SRC = BACKEND / "src"
CONFIG = tomllib.loads((BACKEND / "tach.toml").read_text(encoding="utf-8"))
MODULES = {
    module["path"]: module
    for module in CONFIG["modules"]
    if module["path"].startswith("app.modules.")
}


def test_every_module_folder_is_declared():
    # Neither tool sees a folder without `__init__.py`.
    folders = (SRC / "app/modules").iterdir()
    found = {f"app.modules.{f.name}" for f in folders if f.is_dir()}
    assert found - {"app.modules.__pycache__"} == MODULES.keys()


def test_tach_looks_at_all_the_code_and_every_kind_of_import():
    # Loosening one of these silences rules without breaking any.
    scope = {key: value for key, value in CONFIG.items() if not isinstance(value, list)}
    assert scope == {
        "respect_gitignore": False,
        "root_module": "forbid",
        "ignore_type_checking_imports": False,
        "forbid_circular_dependencies": True,
    }
    assert (CONFIG["source_roots"], CONFIG["exclude"]) == (["src"], [])
    # Without `depends_on` a module may import anything.
    assert not [m["path"] for m in CONFIG["modules"] if "depends_on" not in m]


def test_every_used_module_declares_what_is_public():
    # Tach treats a module that matches no interface as fully public.
    used = {d for m in MODULES.values() for d in m["depends_on"] if d in MODULES}
    public = [
        p for i in CONFIG["interfaces"] if "visibility" not in i for p in i["from"]
    ]
    assert {m for m in used if not any(re.search(p, m) for p in public)} == set()


def test_packages_hold_no_code_in_their_init():
    # A module's public surface is declared in tach.toml, nowhere else.
    inits = SRC.rglob("__init__.py")
    assert not [path for path in inits if path.read_text("utf-8").strip()]


def test_no_repository_is_public():
    exposed = [name for i in CONFIG["interfaces"] for name in i["expose"]]
    assert not [name for name in exposed if "repository" in name]


def test_no_import_is_exempted_in_a_comment():
    files = SRC.rglob("*.py")
    assert not [path for path in files if "tach-ignore" in path.read_text("utf-8")]


def test_no_module_is_imported_by_a_string():
    # Neither tool can follow `importlib.import_module("app....")`.
    found = []
    for path in SRC.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text("utf-8"))):
            match node:
                case (
                    ast.Name(id="import_module" | "__import__")
                    | ast.Attribute(attr="import_module")
                    | ast.alias(name="import_module")
                ):
                    found.append(f"{path.relative_to(SRC)}:{node.lineno}")
    assert found == []
