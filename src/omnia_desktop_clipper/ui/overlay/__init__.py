"""What floats over other apps: the action pill at the cursor, and the OCR region selector.

:class:`ActionOverlay` is the "+" / magnifier / wand / translate pill shown after a select gesture; its
geometry is :mod:`.pill_geometry`, pure arithmetic checked on every platform.
:class:`RegionSelectOverlay` dims the screen for an OCR drag and :func:`grab_region` captures
the rectangle. The widgets are handed out lazily, so the geometry imports without ``QtWidgets``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ...lazy_exports import LazyExports
from .pill_geometry import Area, pill_height, pill_width, place

if TYPE_CHECKING:
    from .action_overlay import ActionOverlay
    from .region_overlay import RegionSelectOverlay, grab_region

__getattr__ = LazyExports(
    __name__,
    {
        "ActionOverlay": ".action_overlay",
        "RegionSelectOverlay": ".region_overlay",
        "grab_region": ".region_overlay",
    },
)

__all__ = [
    "ActionOverlay",
    "Area",
    "RegionSelectOverlay",
    "grab_region",
    "pill_height",
    "pill_width",
    "place",
]
