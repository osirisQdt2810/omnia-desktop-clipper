"""macOS: AppKit answers which app is in front; settings live under Application Support.

It is also where a Qt window is lifted above the frontmost app: promoting the underlying
``NSWindow`` to a status window level with an all-spaces collection behaviour is what makes the
action pill and the panels visible over the app the user is reading in.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .desktop import Desktop

_APP_DIR = "OmniaDesktopClipper"

# NSStatusWindowLevel: above normal and floating windows, below the screen saver.
_STATUS_WINDOW_LEVEL = 25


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

    def promote_over_all_apps(self, widget: Any, *, activate: bool = False) -> None:
        """Raise ``widget``'s ``NSWindow`` above every app (see :meth:`Desktop.promote_over_all_apps`).

        Best-effort: a no-op when pyobjc is unavailable or Qt is not on its Cocoa plugin.
        """
        if not self._is_cocoa():
            # Under a non-Cocoa Qt platform plugin (offscreen, minimal, a test harness) winId() is
            # NOT an NSView pointer. Handing it to objc dereferences a foreign handle and SEGFAULTS
            # — a crash no try/except can catch, so the guard has to come first.
            return
        try:
            import objc
            from AppKit import (
                NSApplication,
                NSWindowCollectionBehaviorCanJoinAllSpaces,
                NSWindowCollectionBehaviorFullScreenAuxiliary,
                NSWindowCollectionBehaviorStationary,
            )

            ns_view = objc.objc_object(c_void_p=int(widget.winId()))
            ns_window = ns_view.window()
            if ns_window is None:
                return
            ns_window.setLevel_(_STATUS_WINDOW_LEVEL)
            ns_window.setCollectionBehavior_(
                NSWindowCollectionBehaviorCanJoinAllSpaces
                | NSWindowCollectionBehaviorStationary
                | NSWindowCollectionBehaviorFullScreenAuxiliary
            )
            ns_window.orderFrontRegardless()  # show over the frontmost app
            if activate:
                # A background (accessory) app cannot focus a window without activating itself.
                NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
                ns_window.makeKeyAndOrderFront_(None)
        except Exception:
            pass

    @staticmethod
    def _is_cocoa() -> bool:
        """Whether Qt is running on the native macOS (Cocoa) platform plugin."""
        try:
            from PyQt6.QtGui import QGuiApplication

            return QGuiApplication.platformName() == "cocoa"
        except Exception:
            return False
