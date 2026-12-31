"""The translation panel: what the translate button opens.

The translation as plain text, the language it came from, and a picker to read it in another
language — for this panel only; the language it starts in is a setting. Indigo, where the
correction panel is green and the lookup panel blue: they open from the same pill over the same
selection, and a glance has to be enough to tell them apart.

Which answer is still wanted is decided in
:mod:`omnia_desktop_clipper.lookup.translation.translation_state`, which has no Qt in it. This
module renders.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Optional

from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QWidget

from ...lookup.translation import Translation, TranslationState
from ..answer_panel import AnswerPanel
from .language_picker import LanguagePicker
from .plain_text_view import PlainTextView

_WIDTH = 440
#: Past this the translation scrolls inside the panel, so Copy stays on screen.
_MAX_TEXT_HEIGHT = 340


class TranslationPanel(AnswerPanel):
    """A frameless, focusable panel showing a selection translated."""

    _state: TranslationState

    def __init__(
        self, on_translate: Optional[Callable[[str, str], None]] = None
    ) -> None:
        """Build the (reusable, singleton) panel.

        Args:
            on_translate: ``(text, target)`` asking omnia for a translation, OFF the UI thread,
                when the user picks another language or tries again. The answer comes back
                through :meth:`apply_translation` / :meth:`report_failure`.
        """
        super().__init__(_WIDTH, TranslationState(), action_style="translateAction")
        self._on_translate = on_translate

    # -- states --------------------------------------------------------------------------

    def start(self, phrase: str, position: tuple[int, int], target: str) -> int:
        """Show the panel immediately in a waiting state, and return the request's ticket."""
        ticket = self._state.start(phrase, target)
        self._open(position)
        return ticket

    def apply_translation(self, ticket: int, translation: Translation) -> None:
        """Show an answer, if it is still the one being waited for."""
        if self._state.accept(ticket, translation):
            self._redraw()

    # -- rendering -----------------------------------------------------------------------

    def _render(self) -> None:
        """Draw whichever state the panel is in."""
        self._clear()
        self._body.addWidget(self._header())
        translation = self._state.translation
        if self._state.error:
            self._body.addWidget(self._message(self._state.error))
            retry = self._action("Try again")
            retry.clicked.connect(self._try_again)
            self._body.addLayout(self._right_aligned(retry))
        elif translation is None:
            self._body.addWidget(self._message("Translating…"))
        else:
            margins = self._shell.contentsMargins()
            self._body.addWidget(
                PlainTextView(
                    translation.text,
                    width=_WIDTH - margins.left() - margins.right(),
                    max_height=_MAX_TEXT_HEIGHT,
                )
            )
            self._body.addLayout(self._right_aligned(self._build_copy_button()))

    def _header(self) -> QWidget:
        """The title, the source language once known, and the language picker."""
        band = QFrame()
        band.setObjectName("translateBand")
        row = QHBoxLayout(band)
        row.setContentsMargins(11, 9, 11, 9)
        row.setSpacing(8)
        title = QLabel("Translation")
        title.setObjectName("lookupTitle")
        row.addWidget(title, 1)
        if self._state.source:
            source = self._message(f"{self._state.source} →")
            source.setWordWrap(False)
            row.addWidget(source)
        row.addWidget(LanguagePicker(self._state.target, self._switch))
        return band

    @staticmethod
    def _right_aligned(button: QWidget) -> QHBoxLayout:
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(button)
        return row

    # -- actions -------------------------------------------------------------------------

    def _switch(self, target: str) -> None:
        """Translate the same text into another language, for this panel only."""
        if self._state.wants(target):
            self._ask(target)

    def _try_again(self) -> None:
        self._ask(self._state.target)

    def _ask(self, target: str) -> None:
        """Start over with the same text: wait, and ask omnia."""
        if self._on_translate is None:
            return
        self._state.start(self._state.phrase, target)
        self._redraw()
        self._on_translate(self._state.phrase, target)

    def _copy_text(self) -> str:
        translation = self._state.translation
        return translation.text if translation is not None else ""
