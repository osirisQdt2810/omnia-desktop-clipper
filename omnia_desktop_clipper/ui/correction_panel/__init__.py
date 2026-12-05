"""The correction panel: what the wand opens — what is wrong with the phrase, and why.

:class:`CorrectionPanel` renders omnia's answer (its rules live, Qt-free, in
:mod:`omnia_desktop_clipper.lookup.phrase_check`), drawing the fixes with the fix list beside
it. A Qt widget, handed out lazily.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ...lazy_exports import LazyExports

if TYPE_CHECKING:
    from .correction_panel import CorrectionPanel

__getattr__ = LazyExports(__name__, {"CorrectionPanel": ".correction_panel"})

__all__ = ["CorrectionPanel"]
