"""What Tach and import-linter let through (docs/backend_refactor/06)."""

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
