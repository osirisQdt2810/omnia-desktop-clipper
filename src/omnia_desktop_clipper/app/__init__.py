"""The application: what wires the clipper together and decides what each capture does.

:class:`ClipperApp` builds every component from the config and wires them;
:class:`TriggerBridge` brings the global hotkeys and the select gesture onto the Qt main thread;
:class:`CaptureController` runs every capture path into one gate; :class:`LookupController`
drives the lookup, correction and translation panels; :class:`MacAccessibility` handles the macOS grant and
AX warm-up. :class:`CaptureAction` is that gate's rule — pure, so it is re-exported eagerly while
the Qt classes are handed out lazily.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..lazy_exports import LazyExports
from .capture_action import CaptureAction

if TYPE_CHECKING:
    from .capture_controller import CaptureController
    from .clipper_app import ClipperApp
    from .lookup_controller import LookupController
    from .mac_accessibility import MacAccessibility
    from .trigger_bridge import TriggerBridge

__getattr__ = LazyExports(
    __name__,
    {
        "CaptureController": ".capture_controller",
        "ClipperApp": ".clipper_app",
        "LookupController": ".lookup_controller",
        "MacAccessibility": ".mac_accessibility",
        "TriggerBridge": ".trigger_bridge",
    },
)

__all__ = [
    "CaptureAction",
    "CaptureController",
    "ClipperApp",
    "LookupController",
    "MacAccessibility",
    "TriggerBridge",
]
