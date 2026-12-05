"""The package tree stays a tree: no folder of a dozen sibling modules, and every package says
what it is for.

The clipper grew the way most code grows — one more module dropped into the nearest folder —
until ``ui/`` held thirteen of them and ``app.py`` did five jobs. The rule that undoes that is
small enough to check mechanically: a package holds at most seven modules of its own (its
``__init__`` aside); past that it is split into subpackages named after a responsibility.

A package that is over the limit today is listed in :data:`_OVER_LIMIT` with its current count.
The list may only shrink: a package that grows fails, and a package that drops back under the
limit (or below its listed count) fails too until its entry is removed or lowered — so the list
can never quietly keep a stale allowance.
"""

from __future__ import annotations

import ast
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_PACKAGE = _ROOT / "omnia_desktop_clipper"
_LIMIT = 7

#: Packages still over the limit, with the module count they had when listed. Shrink only.
_OVER_LIMIT: dict[str, int] = {
    "omnia_desktop_clipper": 8,
    "omnia_desktop_clipper/ui": 13,
}


def _packages() -> list[Path]:
    return sorted(
        init.parent
        for init in _PACKAGE.rglob("__init__.py")
        if "__pycache__" not in init.parts
    )


def _modules(package: Path) -> list[Path]:
    return sorted(p for p in package.glob("*.py") if p.name != "__init__.py")


def _name(package: Path) -> str:
    return package.relative_to(_ROOT).as_posix()


class TestPackageSize:
    def test_no_package_holds_more_than_seven_modules(self) -> None:
        over = {
            _name(package): len(_modules(package))
            for package in _packages()
            if len(_modules(package)) > _OVER_LIMIT.get(_name(package), _LIMIT)
        }

        assert not over, (
            f"over {_LIMIT} modules: {over}. Split the package into subpackages named after "
            "a responsibility before adding to it."
        )

    def test_the_over_limit_list_only_shrinks(self) -> None:
        for name, listed in _OVER_LIMIT.items():
            package = _ROOT / name
            assert package.is_dir(), f"{name} no longer exists: delete its entry"
            count = len(_modules(package))
            assert count > _LIMIT, f"{name} is within the limit now: delete its entry"
            assert count == listed, f"{name} has {count} modules now: lower its entry"


class TestEveryPackageSaysWhatItIsFor:
    def test_every_package_init_has_a_docstring(self) -> None:
        silent = [
            _name(package)
            for package in _packages()
            if not ast.get_docstring(
                ast.parse((package / "__init__.py").read_text(encoding="utf-8"))
            )
        ]

        assert not silent, f"package __init__ without a docstring: {silent}"
