"""Re-export a package's Qt-backed names lazily, so importing the package never needs Qt.

A Linux CI runner has PyQt6 installed but cannot load ``QtWidgets`` (no ``libEGL``), and the
pure modules living beside the widgets — pill geometry, the capture rule, the lookup clients —
are tested there on every run. A package ``__init__`` that imported its widgets eagerly would
make every one of those imports fail. So a package that mixes the two hands its Qt classes out
on first use instead::

    if TYPE_CHECKING:  # what the package re-exports, for readers, type checkers and PyInstaller
        from .lookup_panel import LookupPanel

    __getattr__ = LazyExports(__name__, {"LookupPanel": ".lookup_panel"})

The ``TYPE_CHECKING`` import is not decoration: PyInstaller finds modules by scanning import
statements, and a module reached only through ``importlib`` would be missing from the frozen
app.
"""

from __future__ import annotations

import sys
from collections.abc import Mapping
from importlib import import_module


class LazyExports:
    """A package-level ``__getattr__`` (PEP 562) that imports a listed name on first access."""

    def __init__(self, package: str, names: Mapping[str, str]) -> None:
        """Initialise the table.

        Args:
            package: The package's ``__name__``.
            names: Public name -> the relative module that defines it (``".lookup_panel"``).
        """
        self._package = package
        self._names = dict(names)

    def __call__(self, name: str) -> object:
        """Import ``name``'s module, cache the value on the package, and return it."""
        module = self._names.get(name)
        if module is None:
            raise AttributeError(f"module {self._package!r} has no attribute {name!r}")
        value = getattr(import_module(module, self._package), name)
        # Cached on the package itself, so the next access is a plain attribute lookup.
        setattr(sys.modules[self._package], name, value)
        return value
