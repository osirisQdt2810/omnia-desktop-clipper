"""The global hotkeys and the select-gesture mouse hook, delivered on the Qt main thread.

Hotkey and mouse callbacks fire on pynput's listener threads, so they are bounced to the Qt main
thread via queued signals before touching any UI. The signals are connected to methods of this
QObject, which lives on the main thread: that is what makes each connection queued, whatever
thread the callback fired on.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Optional

from PyQt6.QtCore import QObject, pyqtSignal

from ..triggers import GlobalHotkey, GlobalMouseWatcher


class TriggerBridge(QObject):
    """Owns the pynput listeners and hands what they detect to the main thread."""

    # Emitted from the hotkey (worker) threads; the queued connections run the connected
    # slots on the Qt main thread where this QObject lives.
    _capture_requested = pyqtSignal()
    _ocr_requested = pyqtSignal()
    # Fired from the mouse-watcher thread with the cursor position; the queued connection
    # delivers it on the Qt main thread.
    _gesture = pyqtSignal(int, int)

    def __init__(
        self,
        *,
        hotkey: str,
        ocr_hotkey: str,
        on_capture: Callable[[], None],
        on_ocr: Callable[[], None],
        on_gesture: Callable[[int, int], None],
        parent: Optional[QObject] = None,
    ) -> None:
        """Build the listeners (none is started until :meth:`sync`).

        Args:
            hotkey: The capture hotkey, ``pynput``-style.
            ocr_hotkey: The OCR (screen-region) hotkey.
            on_capture: Called on the main thread when the capture hotkey fires.
            on_ocr: Called on the main thread when the OCR hotkey fires.
            on_gesture: Called on the main thread with ``(x, y)`` after a select gesture.
            parent: The owning QObject (it must live on the main thread).
        """
        super().__init__(parent)
        self._on_capture = on_capture
        self._on_ocr = on_ocr
        self._on_gesture = on_gesture
        self._hotkey = GlobalHotkey(hotkey, self._capture_requested.emit)
        self._ocr_hotkey = GlobalHotkey(ocr_hotkey, self._ocr_requested.emit)
        self._mouse_watcher = GlobalMouseWatcher(self._on_select_gesture)
        self._capture_requested.connect(self._deliver_capture)
        self._ocr_requested.connect(self._deliver_ocr)
        self._gesture.connect(self._deliver_gesture)

    def sync(self, *, listen_for_gestures: bool) -> None:
        """Ensure the keyboard hotkeys are running and start/stop the "+" mouse hook.

        The keyboard hotkey listeners are started ONCE and never stopped/restarted while the app
        runs. pynput's macOS keyboard listener touches the **main-thread-only** Text Input Source
        manager (``TSMGetInputSourceProperty``) from its own thread; restarting it once the Qt run
        loop is live trips ``dispatch_assert_queue`` and **SIGTRAPs the app** (the crash seen when
        toggling Enabled). Leaving them running is harmless — the capture handlers early-return when
        disabled. The "+" mouse hook has no such constraint, so it starts/stops freely.
        """
        self._hotkey.start()  # idempotent: starts once, no-op afterwards; never stopped here
        self._ocr_hotkey.start()
        if listen_for_gestures:
            self._mouse_watcher.start()
        else:
            self._mouse_watcher.stop()

    def stop(self) -> None:
        """Release the OS hotkey + mouse hooks (on quit)."""
        self._hotkey.stop()
        self._ocr_hotkey.stop()
        self._mouse_watcher.stop()

    def _on_select_gesture(self, x: int, y: int) -> None:
        """Mouse-watcher callback (listener thread): hop to the main thread.

        pynput reports coordinates as floats; cast to int here because the queued cross-thread
        ``pyqtSignal(int, int)`` marshals a Python float into the C++ int slot as garbage
        (the "+" then lands at an absurd off-screen position).
        """
        self._gesture.emit(int(x), int(y))

    def _deliver_capture(self) -> None:
        self._on_capture()

    def _deliver_ocr(self) -> None:
        self._on_ocr()

    def _deliver_gesture(self, x: int, y: int) -> None:
        self._on_gesture(x, y)
