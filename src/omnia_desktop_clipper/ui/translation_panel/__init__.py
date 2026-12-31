"""The translation panel: what the translate button opens — the selection in another language.

:class:`TranslationPanel` renders omnia's answer (its rules live, Qt-free, in
:mod:`omnia_desktop_clipper.lookup.translation`), with the language picker and the scrolling
plain text beside it. A Qt widget, handed out lazily.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ...lazy_exports import LazyExports

if TYPE_CHECKING:
    from .translation_panel import TranslationPanel

__getattr__ = LazyExports(__name__, {"TranslationPanel": ".translation_panel"})

__all__ = ["TranslationPanel"]
