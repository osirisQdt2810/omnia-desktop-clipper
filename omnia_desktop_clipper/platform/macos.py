"""macOS: AppKit answers which app is in front; settings live under Application Support."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from .desktop import Desktop

_APP_DIR = "OmniaDesktopClipper"


class MacDesktop(Desktop):
    """The desktop as macOS describes it (AppKit's ``NSWorkspace``, imported lazily)."""

    def _config_dir(self, environ: Mapping[str, str], home: Path) -> Path:
        return home / "Library" / "Application Support" / _APP_DIR

    def frontmost_pid(self) -> int | None:
        """The frontmost application's pid (AppKit; must be called on the main thread)."""
        try:
            from AppKit import NSWorkspace

            app = NSWorkspace.sharedWorkspace().frontmostApplication()
            return None if app is None else int(app.processIdentifier())
        except Exception:
            return None

    def frontmost_app_id(self) -> str:
        """The frontmost app's **bundle id** (``com.google.chrome``), or ``""``.

        Must be called on the main thread (AppKit).
        """
        try:
            from AppKit import NSWorkspace

            app = NSWorkspace.sharedWorkspace().frontmostApplication()
            return "" if app is None else str(app.bundleIdentifier() or "")
        except Exception:
            return ""
