"""Every internal import path resolves — including the ones nothing imports until it runs.

A move is only finished when every reference to the old path is gone, and the references that
survive a move are exactly the ones an ordinary test run does not execute: an import inside a
function (the Windows PDF route imports its helpers at call time), a lazy re-export (a package
that must import on a Linux runner without ``QtWidgets`` hands out its Qt classes on first
use), a build script. Each of those fails on a user's machine rather than in CI.

So the imports are resolved statically, from the source: every ``from omnia_desktop_clipper…``
and every relative import, anywhere in a file, must name a module that exists and a name that
module defines, re-exports or hands out lazily. Then every package's ``__all__`` is imported for
real — the Qt-backed names only where ``QtWidgets`` loads.
"""

from __future__ import annotations

import ast
import importlib
import os
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
#: The source root (the src layout): dotted module paths resolve against this, not the repo root.
_SRC = _ROOT / "src"
_PACKAGE_NAME = "omnia_desktop_clipper"
_PACKAGE = _SRC / _PACKAGE_NAME


def _sources() -> list[Path]:
    files = [
        *_PACKAGE.rglob("*.py"),
        *(_ROOT / "tests").rglob("*.py"),
        _ROOT / "build.py",
        _ROOT / "run_desktop_clipper.py",
        _ROOT / "conftest.py",
    ]
    return sorted(p for p in files if "__pycache__" not in p.parts)


def _module_file(parts: list[str]) -> Path | None:
    """The file behind dotted ``parts`` (a module or a package), or ``None``."""
    base = _SRC.joinpath(*parts)
    for candidate in (base.with_suffix(".py"), base / "__init__.py"):
        if candidate.is_file():
            return candidate
    return None


def _dotted(path: Path) -> list[str]:
    parts = list(path.relative_to(_SRC).with_suffix("").parts)
    return parts[:-1] if parts[-1] == "__init__" else parts


def _package_of(path: Path) -> list[str]:
    parts = _dotted(path)
    return parts if path.name == "__init__.py" else parts[:-1]


def _lazy_table(tree: ast.Module) -> dict[str, str]:
    """The ``{name: ".module"}`` a package hands to ``LazyExports``, or ``{}``."""
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and any(
                isinstance(t, ast.Name) and t.id == "__getattr__" for t in node.targets
            )
            and isinstance(node.value, ast.Call)
            and len(node.value.args) == 2
            and isinstance(node.value.args[1], ast.Dict)
        ):
            table = node.value.args[1]
            return {
                key.value: value.value
                for key, value in zip(table.keys, table.values, strict=True)
                if isinstance(key, ast.Constant) and isinstance(value, ast.Constant)
            }
    return {}


def _all(tree: ast.Module) -> list[str]:
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets)
            and isinstance(node.value, (ast.List, ast.Tuple))
        ):
            return [e.value for e in node.value.elts if isinstance(e, ast.Constant)]
    return []


def _defined(path: Path) -> set[str]:
    """Every name ``path`` defines or imports at module level, plus what it hands out lazily."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set(_lazy_table(tree))
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            names.update(t.id for t in node.targets if isinstance(t, ast.Name))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
        elif isinstance(node, ast.ImportFrom):
            names.update(a.asname or a.name for a in node.names)
        elif isinstance(node, ast.Import):
            names.update(a.asname or a.name.split(".")[0] for a in node.names)
    return names


def _resolves(target: list[str], name: str) -> bool:
    module = _module_file(target)
    if module is None:
        return False
    if module.name == "__init__.py" and _module_file([*target, name]) is not None:
        return True  # a submodule
    return name in _defined(module)


def _internal_imports(path: Path) -> list[tuple[int, list[str], list[str]]]:
    """``(line, target parts, imported names)`` for every internal import in ``path``."""
    found = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom):
            if node.level:
                if _PACKAGE not in path.parents:
                    continue
                base = _package_of(path)
                base = base[: len(base) - (node.level - 1)]
                target = [*base, *(node.module.split(".") if node.module else [])]
            elif node.module and node.module.split(".")[0] == _PACKAGE_NAME:
                target = node.module.split(".")
            else:
                continue
            found.append((node.lineno, target, [a.name for a in node.names]))
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] == _PACKAGE_NAME:
                    found.append((node.lineno, alias.name.split("."), []))
    return found


def _packages() -> list[Path]:
    return sorted(
        init
        for init in _PACKAGE.rglob("__init__.py")
        if "__pycache__" not in init.parts
    )


def _qt_widgets_load() -> bool:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    try:
        import PyQt6.QtWidgets  # noqa: F401
    except ImportError:
        return False
    return True


class TestEveryImportResolves:
    def test_every_internal_import_names_a_real_module_and_name(self) -> None:
        broken = []
        for path in _sources():
            for line, target, names in _internal_imports(path):
                where = f"{path.relative_to(_ROOT)}:{line}"
                if _module_file(target) is None:
                    broken.append(f"{where} no module {'.'.join(target)}")
                    continue
                broken.extend(
                    f"{where} {'.'.join(target)} has no {name}"
                    for name in names
                    if name != "*" and not _resolves(target, name)
                )

        assert not broken, "\n".join(broken)

    def test_every_lazy_export_points_at_a_real_definition(self) -> None:
        broken = []
        for init in _packages():
            package = _dotted(init)
            for name, relative in _lazy_table(
                ast.parse(init.read_text(encoding="utf-8"))
            ).items():
                assert relative.startswith(
                    "."
                ), f"{init}: lazy path {relative} not relative"
                target = [*package, *relative.lstrip(".").split(".")]
                if not _resolves(target, name):
                    broken.append(f"{'.'.join(package)}.{name} -> {relative}")

        assert not broken, f"lazy exports that point nowhere: {broken}"

    def test_every_public_name_is_defined(self) -> None:
        missing = [
            f"{'.'.join(_dotted(init))}.{name}"
            for init in _packages()
            for name in _all(ast.parse(init.read_text(encoding="utf-8")))
            if name not in _defined(init)
        ]

        assert not missing, f"__all__ names nothing defines: {missing}"


class TestEveryPublicNameImports:
    """The static checks above, confirmed by Python itself."""

    @pytest.mark.parametrize("init", _packages(), ids=lambda p: ".".join(_dotted(p)))
    def test_the_package_hands_out_everything_it_lists(self, init: Path) -> None:
        tree = ast.parse(init.read_text(encoding="utf-8"))
        lazy = _lazy_table(tree)
        module = importlib.import_module(".".join(_dotted(init)))
        qt = _qt_widgets_load() if lazy else True
        for name in _all(tree):
            if name in lazy and not qt:
                continue  # a Qt-backed name, on a runner where QtWidgets cannot load
            assert getattr(module, name) is not None
