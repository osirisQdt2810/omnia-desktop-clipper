"""Linux and any other POSIX desktop: XDG settings, and no frontmost-app answer.

Identifying the focused window there means talking to X11 or a compositor-specific Wayland
protocol, which is a different job from this one. The honest consequence is that the browser
hand-off does not happen on Linux, so both clippers may offer to capture in a Linux browser.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from .desktop import Desktop

_APP_DIR = "omnia-desktop-clipper"


class FallbackDesktop(Desktop):
    """The desktop where the clipper knows only the conventions, not the window system."""

    def _config_dir(self, environ: Mapping[str, str], home: Path) -> Path:
        # Honour XDG_CONFIG_HOME, else ~/.config.
        xdg = environ.get("XDG_CONFIG_HOME")
        root = Path(xdg) if xdg else home / ".config"
        return root / _APP_DIR
