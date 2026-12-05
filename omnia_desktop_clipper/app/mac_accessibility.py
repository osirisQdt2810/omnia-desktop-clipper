"""macOS Accessibility for the whole app: be trusted, ask for the grant, keep AX trees warm.

The floating "+" mouse hook and the copy-capture need **Accessibility** on top of Input
Monitoring, and context capture reads the frontmost app's accessibility tree — which Chromium and
Electron apps only build after they are asked. This class owns all three concerns, and is a
no-op everywhere but macOS.
"""

from __future__ import annotations

import sys
from typing import Optional

from PyQt6.QtCore import QObject, QTimer

from ..capture.context.macos import AccessibilityWarmer
from ..platform import Desktop

_WARM_INTERVAL_MS = 1500


class MacAccessibility:
    """Prepares the process for Accessibility, and warms each frontmost app's AX tree once."""

    def __init__(
        self,
        desktop: Desktop,
        parent: QObject,
        *,
        warmer: Optional[AccessibilityWarmer] = None,
        platform_name: Optional[str] = None,
    ) -> None:
        """Initialise (nothing runs until :meth:`prepare` / :meth:`start`).

        Args:
            desktop: Answers which app is in front.
            parent: Owns the warm-up timer (it must live on the main thread).
            warmer: Warms one pid off the main thread (injected for tests).
            platform_name: A ``sys.platform`` override (for tests).
        """
        self._desktop = desktop
        self._is_mac = (
            sys.platform if platform_name is None else platform_name
        ) == "darwin"
        # Context capture reads the frontmost app's accessibility tree, and Chromium/Electron
        # apps only expose one after they are asked (and take a moment to build it). Warm each
        # app the first time it comes to the front, so a gesture never races that build-up.
        self._warmer = warmer if warmer is not None else AccessibilityWarmer()
        self._timer = QTimer(parent)
        self._timer.setInterval(_WARM_INTERVAL_MS)
        self._timer.timeout.connect(self._warm_frontmost)

    def prepare(self) -> None:
        """Get the process ready for the pynput listeners. MUST run before any of them starts."""
        if not self._is_mac:
            return
        self._warm_trust_cache()
        self._request_accessibility()

    def start(self) -> None:
        """Keep the frontmost app's AX tree ready for context capture."""
        self._timer.start()

    def stop(self) -> None:
        """Stop warming (on quit)."""
        self._timer.stop()

    @staticmethod
    def _warm_trust_cache() -> None:
        """Pre-resolve pyobjc's ``AXIsProcessTrusted`` on the main thread before starting pynput.

        pyobjc's lazy constant import is NOT thread-safe — its ``funcmap.pop`` is destructive — so the
        two-plus pynput listener threads (the hotkeys and the "+" mouse hook) racing its FIRST
        resolution crash with ``KeyError: 'AXIsProcessTrusted'`` and die silently: no hotkey, no "+".
        Resolving it once here, single-threaded, caches it so the listener threads read a ready
        attribute. Best-effort (never raises).
        """
        try:
            import HIServices  # from pyobjc-framework-ApplicationServices (pynput's own access path)

            HIServices.AXIsProcessTrusted()
        except Exception:
            pass

    @staticmethod
    def _request_accessibility() -> None:
        """Register this app for Accessibility and prompt to grant it (once).

        pynput gates on ``AXIsProcessTrusted``. Calling ``AXIsProcessTrustedWithOptions`` with the
        prompt option makes the app appear under Privacy & Security → Accessibility and shows the
        grant dialog on first launch (a silent no-op once granted). Input Monitoring is then
        prompted automatically when pynput creates its event tap. Best-effort.
        """
        try:
            from ApplicationServices import (
                AXIsProcessTrustedWithOptions,
                kAXTrustedCheckOptionPrompt,
            )

            AXIsProcessTrustedWithOptions({kAXTrustedCheckOptionPrompt: True})
        except Exception:
            pass

    def _warm_frontmost(self) -> None:
        """Warm the frontmost app's accessibility tree (once per app), off the main thread.

        Resolving the frontmost app is AppKit, so it happens here on the Qt main thread; only the
        pid is handed to the warmer, which does the (possibly slow) AX call on its own thread.

        macOS only, explicitly. ``frontmost_pid`` answers on Windows too (the PDF lookup needs
        it), and this caller would otherwise spawn a daemon thread per distinct foreground app
        that does nothing but fail to import ApplicationServices. Harmless, but threads started
        to do nothing are how a "harmless" becomes a puzzle later.
        """
        if not self._is_mac:
            return
        self._warmer.ensure(self._desktop.frontmost_pid())
