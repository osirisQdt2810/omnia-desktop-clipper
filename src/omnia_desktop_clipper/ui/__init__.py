"""The clipper's windows: the tray, the action pill, the panels, the popup and the settings.

:mod:`.overlay` floats over other apps (the action pill, the OCR region selector);
:class:`~.popover.Popover` is the anchored, fading window every panel is, and
:mod:`.lookup_panel` / :mod:`.correction_panel` / :mod:`.translation_panel` are those panels
(the last two share :class:`~.answer_panel.AnswerPanel`); :mod:`.style` is the theme,
icons and layout they share. Every widget is handed out lazily, so the pure parts underneath
(pill geometry, panel state, the theme) import where ``QtWidgets`` cannot load.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..lazy_exports import LazyExports

if TYPE_CHECKING:
    from .capture_popup import CapturePopup
    from .popover import Popover
    from .settings_dialog import SettingsDialog
    from .tray import TOAST_TITLE, ClipperTray

__getattr__ = LazyExports(
    __name__,
    {
        "CapturePopup": ".capture_popup",
        "ClipperTray": ".tray",
        "Popover": ".popover",
        "SettingsDialog": ".settings_dialog",
        "TOAST_TITLE": ".tray",
    },
)

__all__ = ["TOAST_TITLE", "CapturePopup", "ClipperTray", "Popover", "SettingsDialog"]
