"""Switch on each app's accessibility tree before the user selects anything in it.

Chromium builds its AX tree lazily and Electron apps need ``AXManualAccessibility`` set before
they expose one at all, so a capture that asked cold would read nothing. Warming the frontmost
app once, on a background thread, means the tree is ready long before a gesture needs it.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Optional

from ..context_provider import AX_TIMEOUT_SECONDS

# Warm-up polling: Chromium needs a couple of seconds of being asked before its renderer tree
# appears, so one query is not enough. Bounded so a non-AX app costs at most a few idle seconds
# on a background thread, once.
_WARM_ATTEMPTS = 12
_WARM_DELAY_SECONDS = 0.5


def warm_accessibility(
    pid: int, attempts: int = _WARM_ATTEMPTS, delay: float = _WARM_DELAY_SECONDS
) -> bool:
    """Switch on (and pre-build) an app's accessibility tree. Safe to call repeatedly.

    Chromium builds its AX tree lazily and Electron apps need ``AXManualAccessibility`` set
    before they expose one at all. Crucially, ONE query is not enough for Chromium: it answers
    ``kAXErrorNoValue`` for a couple of seconds while the renderer tree is constructed, and only
    sustained asking makes it appear — a single-shot warm left Chrome permanently unreadable and
    the captured context stuck at one word. So this polls until the app answers or the attempts
    run out.

    Runs OFF the capture path (a background thread; see :class:`AccessibilityWarmer`), so the
    polling never delays the "+" or the capture itself.

    Args:
        pid: The target application's process id.
        attempts: How many times to ask before giving up.
        delay: Seconds between attempts.

    Returns:
        Whether the app ended up answering AX queries.
    """
    try:  # pragma: no cover - macOS + Accessibility permission only
        import time

        from ApplicationServices import (
            AXUIElementCopyAttributeValue,
            AXUIElementCreateApplication,
            AXUIElementSetAttributeValue,
            AXUIElementSetMessagingTimeout,
        )

        ax_app = AXUIElementCreateApplication(pid)
        AXUIElementSetMessagingTimeout(ax_app, AX_TIMEOUT_SECONDS)
        # Two different opt-ins, because no single one covers both families:
        #   AXManualAccessibility  — Electron's documented switch (VSCode, Slack, …);
        #   AXEnhancedUserInterface — the flag AppKit sets when VoiceOver runs, which is what
        #                             makes Chrome build its renderer tree.
        # Whichever the app does not understand simply returns an error we ignore.
        for attribute in ("AXManualAccessibility", "AXEnhancedUserInterface"):
            AXUIElementSetAttributeValue(ax_app, attribute, True)
        for attempt in range(max(1, attempts)):
            err, focused = AXUIElementCopyAttributeValue(
                ax_app, "AXFocusedUIElement", None
            )
            if err == 0 and focused is not None:
                return True
            if attempt < attempts - 1:
                time.sleep(delay)
        return False
    except Exception:
        return False


def _thread_spawn(work: Callable[[], Any]) -> None:
    """Run ``work`` on a throwaway daemon thread (never blocks the Qt main thread)."""
    import threading

    threading.Thread(target=work, daemon=True).start()


class AccessibilityWarmer:
    """Warms each app's AX tree once, the first time that app comes to the front.

    Chromium needs ~2s from the first query before its tree is readable, so warming lazily at
    gesture time would still miss the very capture that triggered it. Polling the frontmost app
    instead means the tree is ready long before the user selects anything.

    Warming is dispatched to a background thread because an unresponsive app can hold the AX
    call for up to the messaging timeout; the caller (a Qt timer) must not block on that. Only
    the *pid* crosses the thread boundary — resolving the frontmost app is AppKit, which the
    caller does on the main thread.
    """

    def __init__(
        self,
        warm: Callable[[int], bool] = warm_accessibility,
        spawn: Callable[[Callable[[], Any]], None] = _thread_spawn,
    ) -> None:
        """Initialise the warmer.

        Args:
            warm: The per-pid warm-up call (injected for tests).
            spawn: Runs a callable off the caller's thread (injected for tests).
        """
        self._warm = warm
        self._spawn = spawn
        self._seen: set[int] = set()

    def ensure(self, pid: Optional[int]) -> bool:
        """Warm ``pid`` unless it was warmed already. Returns whether a warm was dispatched."""
        if pid is None or pid in self._seen:
            return False
        self._seen.add(pid)
        self._spawn(lambda: self._warm(pid))
        return True
