"""What one module hands to another (docs/backend_refactor/06). Tach checks who
imports a name, not what the name gives away."""

import importlib
import inspect
import re
import tomllib
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

BACKEND = Path(__file__).resolve().parents[2]
SRC = BACKEND / "src"
INTERFACES = tomllib.loads((BACKEND / "tach.toml").read_text(encoding="utf-8"))[
    "interfaces"
]


def _files() -> Iterator[tuple[str, str, ModuleType]]:
    """(owner, path inside it, module) of every file of every module."""
    for path in sorted((SRC / "app/modules").rglob("*.py")):
        if path.stem == "__init__":
            continue
        parts = path.relative_to(SRC).with_suffix("").parts
        owner, inside = ".".join(parts[:3]), ".".join(parts[3:])
        yield owner, inside, importlib.import_module(f"{owner}.{inside}")


def _exposed(owner: str, name: str) -> bool:
    return any(
        re.search(source, owner) and re.search(pattern, name)
        for interface in INTERFACES
        for source in interface["from"]
        for pattern in interface["expose"]
    )


def _public_functions(name: str, value: object) -> Iterator[tuple[str, object]]:
    if inspect.isfunction(value):
        yield name, value
    elif inspect.isclass(value):
        for method, member in inspect.getmembers(value):
            if not method.startswith("_") and inspect.isfunction(member):
                yield f"{name}.{method}", member


def test_a_module_exposes_names_not_whole_files():
    # A file as interface makes everything in it public, now and later.
    whole = [
        f"{owner}.{inside}" for owner, inside, _ in _files() if _exposed(owner, inside)
    ]
    assert whole == []


def test_public_functions_say_what_they_return_and_never_a_database_row():
    # A row's shape is its owner's SQL: another module reading it by column
    # name breaks at run time when a column changes.
    wrong = []
    for owner, inside, module in _files():
        for name, value in vars(module).items():
            if getattr(value, "__module__", None) != module.__name__ or not _exposed(
                owner, f"{inside}.{name}"
            ):
                continue
            for label, function in _public_functions(name, value):
                signature = inspect.signature(function)  # type: ignore[arg-type]
                if (
                    signature.return_annotation is inspect.Signature.empty
                    or "RowMapping" in str(signature)
                ):
                    wrong.append(f"{owner}.{inside}.{label}")
    assert wrong == []
