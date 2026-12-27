"""Table ownership (docs/backend_refactor/07): one module writes a table, and
every read of another module's table is listed. No import linter sees this,
because reading and writing import the same table object."""

import ast
import importlib
import inspect
from collections import defaultdict
from pathlib import Path
from types import ModuleType

from sqlalchemy import Table, delete, insert, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

MODULES = Path(__file__).resolve().parents[2] / "src/app/modules"

OWNED = {
    "auth": {"users", "user_accounts", "refresh_tokens", "verifications"},
    "authorization": {"permissions"},
    "organizations": {
        "organizations",
        "organization_members",
        "organization_invitations",
        "organization_roles",
        "role_permissions",
        "member_role_assignments",
    },
    "workspaces": {"workspaces"},
    "llm": {"llm_connections", "llm_models", "llm_model_assignments"},
    "files": {"stored_files"},
    "folders": {"conversation_folders"},
    "conversations": {
        "conversations",
        "turns",
        "turn_files",
        "conversation_participants",
        "conversation_user_state",
    },
    "shares": {
        "conversation_shares",
        "share_snapshots",
        "share_snapshot_turns",
        "share_snapshot_files",
        "share_snapshot_turn_files",
        "conversation_copy_jobs",
        "conversation_copy_files",
    },
}

# Reads that would otherwise need one query per row. Read only.
BORROWED = {
    "workspaces": {"organizations", "organization_members"},
    "authorization": {
        "organization_roles",
        "role_permissions",
        "member_role_assignments",
    },
    "organizations": {"permissions", "users", "workspaces"},
    "conversations": {
        "workspaces",
        "organization_members",
        "users",
        "stored_files",
        "conversation_copy_jobs",
    },
    "shares": {"stored_files"},
    "files": {"turn_files", "share_snapshot_files", "conversation_copy_files"},
}

WRITES = (insert, pg_insert, update, delete)


def _loaded() -> list[tuple[str, ModuleType]]:
    found = []
    for path in sorted(MODULES.rglob("*.py")):
        parts = path.relative_to(MODULES).with_suffix("").parts
        name = f"app.modules.{'.'.join(parts)}"
        found.append((parts[0], importlib.import_module(name)))
    return found


def _writes(module: ModuleType) -> set[str]:
    """The tables a module writes: `insert(table)` under any imported name, and
    `table.insert()`."""
    tables = set()
    for node in ast.walk(ast.parse(inspect.getsource(module))):
        match node:
            case ast.Call(func=ast.Name(id=name), args=[target, *_]) if any(
                getattr(module, name, None) is write for write in WRITES
            ):
                pass
            case ast.Call(
                func=ast.Attribute(value=ast.Name() as target, attr=attr)
            ) if attr in {"insert", "update", "delete"} and isinstance(
                getattr(module, target.id, None), Table
            ):
                pass
            case _:
                continue
        assert isinstance(target, ast.Name), ast.unparse(node)
        tables.add(getattr(module, target.id).name)
    return tables


def test_a_table_has_one_owner():
    names = [table for tables in OWNED.values() for table in tables]
    assert len(names) == len(set(names))


def test_only_the_owner_writes_a_table():
    for owner, module in _loaded():
        foreign = _writes(module) - OWNED.get(owner, set())
        assert not foreign, f"{module.__name__} writes {foreign}"


def test_reads_of_a_foreign_table_are_listed():
    used = defaultdict(set)
    for owner, module in _loaded():
        used[owner] |= {t.name for t in vars(module).values() if isinstance(t, Table)}
    borrowed = {o: names - OWNED.get(o, set()) for o, names in used.items()}
    assert {o: names for o, names in borrowed.items() if names} == BORROWED


def test_a_repository_never_ends_the_transaction():
    for path in MODULES.rglob("*repository.py"):
        source = path.read_text("utf-8")
        assert ".commit(" not in source and ".rollback(" not in source, path
