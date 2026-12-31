"""What the panels that answer about a selection share: the request's life, messages, Copy.

The correction panel and the translation panel are the same thing with different content: the
pill opens them waiting, the answer (or a failure) arrives later from a worker thread, only the
latest request's answer may land, and the result can be copied. That behaviour lives here once;
each panel draws its own header and answer.
"""

from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import QLabel, QPushButton

from ..lookup.panel_request import PanelRequest
from .popover import Popover

#: How long the Copy button says it worked before going back to offering to do it again.
_COPIED_MS = 1400


class AnswerPanel(Popover):
    """A popover showing omnia's answer about a selection, held in a :class:`PanelRequest`."""

    def __init__(self, width: int, state: PanelRequest, action_style: str) -> None:
        """Build the panel.

        Args:
            width: The panel's fixed width in pixels.
            state: What the panel is showing. Its ``fail`` takes ``(ticket, message)``.
            action_style: The stylesheet name of this panel's buttons (they carry its accent).
        """
        super().__init__(width)
        self._state = state
        self._action_style = action_style
        self._position = (0, 0)
        self._copy_button: Optional[QPushButton] = None

    def hideEvent(self, event) -> None:  # noqa: N802 - Qt's own name
        """Abandon whatever request was in flight when the panel went away.

        Dismissing the panel is the user saying they are done with that answer, and
        :meth:`_present` shows, raises and ACTIVATES unconditionally — so an answer accepted
        after a dismissal does not merely draw into a hidden widget, it pops the panel back onto
        the screen at the old position and takes keyboard focus from whatever the user has since
        started typing in.

        Abandoned here rather than by checking ``isVisible()`` in each entry point, because
        ``hideEvent`` is the one place every dismissal route passes through: Escape, the
        WindowDeactivate auto-hide, and an explicit ``hide()`` from a new selection.
        """
        self._state.abandon()
        super().hideEvent(event)

    def ticket(self) -> int:
        """The request currently being waited for."""
        return self._state.ticket

    def report_failure(self, ticket: int, message: str) -> None:
        """Show that the request could not be answered, if it is still being waited for."""
        if self._state.fail(ticket, message):
            self._redraw()

    # -- rendering -----------------------------------------------------------------------

    def _render(self) -> None:
        """Draw whichever state the panel is in."""
        raise NotImplementedError

    def _open(self, position: tuple[int, int]) -> None:
        """Draw the current state and show the panel beside ``position``."""
        self._position = position
        self._render()
        self._present(position)

    def _redraw(self) -> None:
        """Draw the current state where the panel already is."""
        self._render()
        self._present(self._position, fresh=False)

    def _forget_content(self) -> None:
        # The old content owns the button; drop the handle with it, or a later "Copied" would be
        # written onto a widget Qt has already deleted.
        self._copy_button = None

    @staticmethod
    def _message(text: str) -> QLabel:
        label = QLabel(text)
        # A message can quote the service or a provider: it is text, whatever it looks like.
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setObjectName("lookupSubtitle")
        label.setWordWrap(True)
        return label

    def _action(self, text: str) -> QPushButton:
        """A small button in this panel's style."""
        button = QPushButton(text)
        button.setObjectName(self._action_style)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        return button

    # -- copying -------------------------------------------------------------------------

    def _copy_text(self) -> str:
        """The plain text the Copy button puts on the clipboard, or ``""`` for none."""
        raise NotImplementedError

    def _build_copy_button(self) -> QPushButton:
        """The Copy button for the answer on screen."""
        button = self._action("Copy")
        button.clicked.connect(self._copy)
        self._copy_button = button
        return button

    def _copy(self) -> None:
        """Put the answer on the clipboard, plain: what the user wants is text they can paste."""
        text = self._copy_text()
        clipboard = QGuiApplication.clipboard()
        if not text or clipboard is None:
            return
        clipboard.setText(text)
        button = self._copy_button
        if button is None:
            return
        # Said ON the button rather than in a toast: it is the answer to pressing THAT control,
        # and a toast for it would cover the sentence it just copied.
        button.setText("Copied")
        QTimer.singleShot(_COPIED_MS, lambda: self._restore_copy(button))

    def _restore_copy(self, button: QPushButton) -> None:
        """Put the Copy button back, if it is still the one on screen."""
        # A redraw between the click and the timer destroys the button. `self._copy_button` is
        # cleared by `_clear`, so comparing against it is what stops this touching a deleted
        # widget — which Qt reports as a RuntimeError from a lambda nobody can trace.
        if button is self._copy_button:
            button.setText("Copy")
