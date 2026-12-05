"""The lookup panel: what the magnifier opens — the card Anki already has for a word.

:class:`LookupPanel` is the controller (states, switcher, regeneration round-trip), drawing with
the card header, the field list and the media blocks beside it; :class:`LookupPanelState` is
what it shows, with no Qt in it. The panel is a Qt widget and is handed out lazily, so the state
imports where ``QtWidgets`` cannot load.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ...lazy_exports import LazyExports
from .panel_state import LookupPanelState

if TYPE_CHECKING:
    from .lookup_panel import LookupPanel

__getattr__ = LazyExports(__name__, {"LookupPanel": ".lookup_panel"})

__all__ = ["LookupPanel", "LookupPanelState"]
