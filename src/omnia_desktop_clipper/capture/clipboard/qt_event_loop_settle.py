"""The capture's settle wait, spent pumping Qt's event loop instead of blocking it.

Imports PyQt6 lazily, inside :meth:`QtEventLoopSettle.__call__`, so importing this module never
requires it.
"""

from __future__ import annotations

import time


class QtEventLoopSettle:
    """The settle wait, spent PUMPING Qt's event loop instead of blocking it.

    This exists because a plain ``time.sleep`` makes the capture return nothing on Windows, and
    it is not obvious why. Qt learns that another application put something on the clipboard by
    processing a native window message (``WM_CLIPBOARDUPDATE`` and the delayed-rendering
    handshake behind it). :meth:`ClipboardCapture.capture` runs on the Qt main thread, so a
    blocking sleep there means those messages are never processed during the one window that
    matters: ``get_text()`` then reports the value we ourselves wrote a moment earlier — the
    empty string used to tell "nothing was selected" apart from a real copy — and every capture
    comes back ``None``. No "+" ever appears, and the hotkey capture silently adds nothing.

    macOS never showed this. ``NSPasteboard`` is polled on access (Qt compares its
    ``changeCount``), so the answer is correct with no event processing at all, which is why the
    blocking sleep survived review and shipped.

    Pumping is confined to this class so the algorithm in :class:`ClipboardCapture` stays free of
    Qt and keeps unit-testing headless with an injected no-op sleep.
    """

    def __init__(self, *, slice_seconds: float = 0.01) -> None:
        """Initialise the settle.

        Args:
            slice_seconds: How long to sleep between pumps. Small enough that the clipboard
                message is picked up promptly, large enough not to spin a core.
        """
        self._slice = slice_seconds

    def __call__(self, seconds: float) -> None:
        """Wait ``seconds``, processing pending Qt events throughout.

        User input is excluded from the pump because nothing here needs it: the clipboard
        arrives as a system message, so the exclusion costs the capture nothing (measured on
        Windows, not assumed) while keeping stray clicks off our own widgets mid-capture.

        IT IS NOT THE RE-ENTRANCY DEFENCE, and an earlier version of this docstring wrongly
        said it was. ``ExcludeUserInputEvents`` filters Qt's own input queue; every gesture and
        hotkey in this app arrives on a pynput listener thread and crosses to the GUI thread as
        a QUEUED SIGNAL, which ``processEvents`` delivers whatever the flag says. Re-entrancy is
        refused by :meth:`ClipboardCapture.capture` and by the app's own busy check, both of
        which work regardless of how the event got here.
        """
        from PyQt6.QtCore import QEventLoop
        from PyQt6.QtWidgets import QApplication

        end = time.monotonic() + seconds
        while True:
            QApplication.processEvents(
                QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents
            )
            remaining = end - time.monotonic()
            if remaining <= 0:
                return
            time.sleep(min(self._slice, remaining))
