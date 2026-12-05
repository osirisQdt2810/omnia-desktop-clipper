"""The pynput copy emitter: synthesises Cmd+C / Ctrl+C behind :class:`CopyEmitter`.

Imports pynput lazily, inside the constructor, so importing this module never requires it.
"""

from __future__ import annotations

from .clipboard_capture import CopyEmitter


class PynputCopyEmitter(CopyEmitter):
    """pynput-backed emitter of the Cmd+C (macOS) / Ctrl+C copy shortcut."""

    def __init__(self, use_command_key: bool) -> None:
        from pynput.keyboard import Controller, Key

        self._controller = Controller()
        self._modifier = Key.cmd if use_command_key else Key.ctrl

    def emit(self) -> None:
        with self._controller.pressed(self._modifier):
            self._controller.press("c")
            self._controller.release("c")
