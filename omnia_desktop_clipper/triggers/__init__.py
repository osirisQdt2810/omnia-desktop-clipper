"""What starts a capture: the global hotkeys and the select-gesture mouse hook.

:class:`GlobalHotkey` and :class:`GlobalMouseWatcher` are thin pynput wrappers (imported lazily,
so this package imports without pynput); :class:`SelectionGestureDetector` is the pure state
machine that decides when a mouse gesture probably selected text. Every callback fires on a
pynput listener thread — the caller marshals UI work back to the Qt main thread.
"""

from __future__ import annotations

from .global_hotkey import GlobalHotkey
from .global_mouse_watcher import GlobalMouseWatcher
from .selection_gesture_detector import MouseGesture, SelectionGestureDetector

__all__ = [
    "GlobalHotkey",
    "GlobalMouseWatcher",
    "MouseGesture",
    "SelectionGestureDetector",
]
