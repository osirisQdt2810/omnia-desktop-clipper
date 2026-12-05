"""Capture the selection by synthesising copy and reading the clipboard back.

:class:`ClipboardCapture` is the algorithm, injected with a :class:`ClipboardAccessor` and a
:class:`CopyEmitter` so it tests headless; the Qt clipboard, the pynput copy emitter and the
event-loop-pumping settle are the runtime backends, wired by
:meth:`ClipboardCapture.for_desktop`. Every backend imports its heavy dependency lazily, so
importing this package never requires PyQt6 or pynput.
"""

from __future__ import annotations

from .clipboard_capture import ClipboardAccessor, ClipboardCapture, CopyEmitter
from .pynput_copy_emitter import PynputCopyEmitter
from .qt_clipboard import QtClipboard
from .qt_event_loop_settle import QtEventLoopSettle

__all__ = [
    "ClipboardAccessor",
    "ClipboardCapture",
    "CopyEmitter",
    "PynputCopyEmitter",
    "QtClipboard",
    "QtEventLoopSettle",
]
