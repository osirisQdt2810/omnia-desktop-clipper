"""Clipboard-based selection capture: the algorithm and the two seams it is injected with.

The core algorithm (:class:`ClipboardCapture`) is dependency-injected: it takes a
:class:`ClipboardAccessor` and a :class:`CopyEmitter`, so it unit-tests headless
with fakes. The concrete Qt/pynput backends live in sibling modules and import their
heavy deps lazily (inside methods), so importing this module never requires
PyQt6/pynput.
"""

from __future__ import annotations

import abc
import time
from collections.abc import Callable

from ..selection_capture import SelectionCapture

# How long to wait after synthesising copy before reading the clipboard back.
_DEFAULT_SETTLE_SECONDS = 0.15


class ClipboardAccessor(abc.ABC):
    """Reads and writes the system clipboard's plain text, and snapshots its full content."""

    @abc.abstractmethod
    def get_text(self) -> str:
        """Return the clipboard's current plain text (``""`` if empty)."""

    @abc.abstractmethod
    def set_text(self, text: str) -> None:
        """Replace the clipboard's plain text with ``text``."""

    @abc.abstractmethod
    def snapshot(self) -> object:
        """Return an opaque snapshot of the FULL clipboard (text, image, files, …).

        Paired with :meth:`restore` so a capture can preserve non-text content (an image or
        copied files) that a plain-text save/restore would silently wipe.
        """

    @abc.abstractmethod
    def restore(self, snapshot: object) -> None:
        """Restore a snapshot previously returned by :meth:`snapshot`."""


class CopyEmitter(abc.ABC):
    """Synthesises the platform copy shortcut (Cmd+C on macOS, else Ctrl+C)."""

    @abc.abstractmethod
    def emit(self) -> None:
        """Send the copy keystroke to the focused application."""


class ClipboardCapture(SelectionCapture):
    """Capture the selection by synthesising copy and diffing the clipboard.

    It snapshots the current clipboard (its FULL content — text, image, or files), clears the
    text, synthesises the copy shortcut, reads whatever the focused app copied, then restores the
    snapshot so the capture is non-destructive even when the clipboard held non-text content.
    Clearing first lets it distinguish "the app copied the selection" from "nothing was selected"
    (clipboard stays empty).
    """

    def __init__(
        self,
        clipboard: ClipboardAccessor,
        copy_emitter: CopyEmitter,
        *,
        settle_seconds: float = _DEFAULT_SETTLE_SECONDS,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        """Initialise the capture.

        Args:
            clipboard: The clipboard accessor to read/write.
            copy_emitter: The copy-keystroke emitter.
            settle_seconds: How long to wait for the app to write the clipboard.
            sleep: The sleep function (inject a no-op in tests).
        """
        self._clipboard = clipboard
        self._copy_emitter = copy_emitter
        self._settle_seconds = settle_seconds
        self._sleep = sleep
        self._in_flight = False

    def capture(self) -> str | None:
        """Return the selected text (stripped), or ``None`` if nothing captured.

        RE-ENTRANT CALLS ARE REFUSED, and that is a correctness guard rather than an
        optimisation. The settle is spent pumping the host's event loop (see
        :class:`QtEventLoopSettle`), and a pump delivers queued cross-thread signals — which is
        how every gesture and hotkey in this app arrives. Without this flag a second gesture
        during the settle re-enters here, snapshots the ALREADY-CLEARED clipboard, and restores
        that empty snapshot on its way out; the outer call then reads "" and reports nothing
        selected, so the gesture the user actually made produces no "+".

        Refusing is the honest answer: between ``set_text("")`` and ``restore`` the clipboard
        does not hold the user's data, so there is nothing a nested call could truthfully
        return.
        """
        if self._in_flight:
            return None
        self._in_flight = True
        try:
            # Snapshot the FULL clipboard (not just its text) so restoring can't wipe a copied
            # image or file list — a plain get_text()/set_text() round-trip would replace those
            # with "".
            snapshot = self._clipboard.snapshot()
            try:
                self._clipboard.set_text("")
                self._copy_emitter.emit()
                self._sleep(self._settle_seconds)
                captured = self._clipboard.get_text()
            finally:
                self._clipboard.restore(snapshot)
        finally:
            # The reset sits OUTSIDE everything that can throw, and the nesting exists only for
            # that. `snapshot()` and `restore()` both talk to a QMimeData Qt owns and may
            # discard mid-call, and either raising with the flag still set would leave
            # `in_flight` True for the rest of the session: no "+", a hotkey that adds nothing,
            # and no error anywhere — the exact silent death this class was fixed to end,
            # re-entered through the guard meant to protect it.
            self._in_flight = False
        captured = captured.strip()
        return captured or None

    @property
    def in_flight(self) -> bool:
        """Whether a capture is running right now.

        Public because the GUI needs it too: this class can refuse a nested capture, but it
        cannot stop a pumped signal from opening a MODAL dialog underneath the ``finally``
        above — and a modal runs its own event loop, so the user can sit there copying things
        while this call's ``restore`` waits to overwrite the clipboard with what was there
        before their gesture.
        """
        return self._in_flight

    @classmethod
    def for_desktop(cls, *, use_command_key: bool) -> ClipboardCapture:
        """Wire the concrete Qt clipboard + pynput emitter (runtime only).

        The settle is :class:`QtEventLoopSettle`, not ``time.sleep`` — see that class for why a
        blocking wait returns an empty capture on Windows.

        The backends are imported here rather than at module scope: each of them imports this
        module for the seam it implements.

        Args:
            use_command_key: Use Cmd (macOS) instead of Ctrl for the copy shortcut.

        Returns:
            A ready-to-use :class:`ClipboardCapture`.
        """
        from .pynput_copy_emitter import PynputCopyEmitter
        from .qt_clipboard import QtClipboard
        from .qt_event_loop_settle import QtEventLoopSettle

        return cls(
            QtClipboard(),
            PynputCopyEmitter(use_command_key),
            sleep=QtEventLoopSettle(),
        )
