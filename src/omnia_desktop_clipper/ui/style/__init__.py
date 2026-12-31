"""How the clipper's windows look: the colour theme, the painted icons, the wrapping layout.

:mod:`.theme` is plain data plus one stylesheet builder (no Qt at import, so it is re-exported
eagerly); the icons and :class:`FlowLayout` are Qt and are handed out lazily.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ...lazy_exports import LazyExports
from .theme import Palette, palette, stylesheet

if TYPE_CHECKING:
    from .flow_layout import FlowLayout, flow_widget
    from .icon import (
        plus_icon,
        plus_pixmap,
        search_icon,
        translate_icon,
        wand_icon,
    )

__getattr__ = LazyExports(
    __name__,
    {
        "FlowLayout": ".flow_layout",
        "flow_widget": ".flow_layout",
        "plus_icon": ".icon",
        "plus_pixmap": ".icon",
        "search_icon": ".icon",
        "translate_icon": ".icon",
        "wand_icon": ".icon",
    },
)

__all__ = [
    "FlowLayout",
    "Palette",
    "flow_widget",
    "palette",
    "plus_icon",
    "plus_pixmap",
    "search_icon",
    "stylesheet",
    "translate_icon",
    "wand_icon",
]
