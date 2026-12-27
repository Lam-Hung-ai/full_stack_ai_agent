"""Table ownership (docs/backend_refactor/07): one module writes a table, and
every read of another module's table is listed; so is every write the database
makes on its own. No import linter sees this, because reading and writing
import the same table object."""

import ast
import importlib
import inspect
import re
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import sqlalchemy
from sqlalchemy import Table, delete, insert, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

BACKEND = Path(__file__).resolve().parents[2]
MODULES = BACKEND / "src/app/modules"
SCHEMA = (BACKEND.parent / "db/schema/schema.sql").read_text(encoding="utf-8")
TABLES = "app.infrastructure.database.generated_tables"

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
        "conversation_copy_jobs",
    },
    "files": {"turn_files", "share_snapshot_files", "conversation_copy_files"},
}

#: What PostgreSQL itself changes in another module's table: (table changed by
#: the owner, table that follows) -> how. Each keeps a rule even when the code
#: forgets it: who left or lost a chat must not keep reading it.
FOLLOWS = {
    ("organizations", "workspaces"): "provision_organization",
    ("users", "workspaces"): "provision_personal_workspace",
    ("organization_members", "conversation_participants"): (
        "ON DELETE CASCADE, revoke_departed_member_participation"
    ),
    ("organization_members", "conversation_user_state"): (
        "ON DELETE CASCADE, revoke_departed_member_participation"
    ),
    ("organization_members", "conversation_shares"): "revoke_departed_member_shares",
    ("conversations", "conversation_shares"): "revoke_deleted_conversation_shares",
    ("conversation_folders", "conversations"): "ON DELETE SET NULL",
    ("conversation_folders", "conversation_user_state"): "ON DELETE SET NULL",
    ("users", "stored_files"): "ON DELETE SET NULL",
}

WRITES = (insert, pg_insert, update, delete)
OWNER = {table: module for module, tables in OWNED.items() for table in tables}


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


def test_tables_are_imported_by_name_at_the_top_of_a_file():
    # The two tests above look at the names a file holds: a table reached
    # through its module, or imported inside a function, would escape them.
    package, _, module = TABLES.rpartition(".")
    found = []
    for path in MODULES.rglob("*.py"):
        tree = ast.parse(path.read_text("utf-8"))
        for node in ast.walk(tree):
            match node:
                case ast.ImportFrom(module=name) if name == TABLES:
                    bad = node not in tree.body
                case ast.ImportFrom(module=name, names=names) if name == package:
                    bad = any(alias.name == module for alias in names)
                case ast.Import(names=names):
                    bad = any(alias.name == TABLES for alias in names)
                case _:
                    continue
            if bad:
                found.append(f"{path.relative_to(MODULES)}:{node.lineno}")
    assert found == []


def _handwritten(module: ModuleType) -> Iterator[tuple[int, ast.expr]]:
    """The SQL given to `text()` and `exec_driver_sql()`."""
    for node in ast.walk(ast.parse(inspect.getsource(module))):
        match node:
            case ast.Call(func=ast.Name(id=name), args=[sql, *_]) if (
                getattr(module, name, None) is sqlalchemy.text
            ):
                yield node.lineno, sql
            case ast.Call(func=ast.Attribute(attr=attr), args=[sql, *_]) if attr in {
                "text",
                "exec_driver_sql",
            }:
                yield node.lineno, sql


def test_handwritten_sql_writes_nothing_and_names_only_known_tables():
    # Writes go through `insert`, `update` and `delete`, which the test above
    # can read; SQL put together from pieces cannot be checked at all.
    writing = re.compile(r"\b(insert|update|delete|merge|truncate|copy)\b", re.I)
    wrong = []
    for owner, module in _loaded():
        known = OWNED.get(owner, set()) | BORROWED.get(owner, set())
        for line, sql in _handwritten(module):
            words = (
                set(re.findall(r"\w+", sql.value))
                if isinstance(sql, ast.Constant) and isinstance(sql.value, str)
                else None
            )
            if (
                words is None
                or writing.search(" ".join(words))
                or words & (OWNER.keys() - known)
            ):
                wrong.append(f"{module.__name__}:{line}")
    assert wrong == []


def _followers() -> dict[tuple[str, str], set[str]]:
    """Every write in schema.sql that crosses from one owner to another."""
    found = defaultdict(set)
    keys = re.compile(
        r"ALTER TABLE ONLY chat_app\.(\w+)\s+ADD CONSTRAINT \w+ FOREIGN KEY "
        r"\([^)]*\) REFERENCES chat_app\.(\w+)\([^)]*\) ON DELETE (CASCADE|SET NULL)"
    )
    for table, changed, action in keys.findall(SCHEMA):
        found[changed, table].add(f"ON DELETE {action}")
    bodies = dict(
        re.findall(r"CREATE FUNCTION chat_app\.(\w+)\(.*?\$\$(.*?)\$\$", SCHEMA, re.S)
    )
    triggers = re.compile(
        r"CREATE (?:CONSTRAINT )?TRIGGER \w+ [^;]*? ON chat_app\.(\w+) [^;]*?"
        r"EXECUTE FUNCTION chat_app\.(\w+)\(",
    )
    written = re.compile(r"(?:INSERT INTO|UPDATE|DELETE FROM)\s+(?:chat_app\.)?(\w+)")
    for changed, function in triggers.findall(SCHEMA):
        for table in written.findall(bodies[function]):
            if table in OWNER:
                found[changed, table].add(function)
    return {
        pair: how for pair, how in found.items() if OWNER[pair[0]] != OWNER[pair[1]]
    }


def test_every_table_belongs_to_a_module():
    tables = set(re.findall(r"CREATE TABLE chat_app\.(\w+)", SCHEMA))
    assert tables == OWNER.keys()


def test_writes_the_database_makes_across_modules_are_listed():
    assert {
        pair: ", ".join(sorted(how)) for pair, how in _followers().items()
    } == FOLLOWS


def test_a_repository_never_ends_the_transaction():
    for path in MODULES.rglob("*repository.py"):
        source = path.read_text("utf-8")
        assert ".commit(" not in source and ".rollback(" not in source, path
