"""The correction panel: what the wand opens — what is wrong with the phrase, and why.

The lookup panel answers *"is this word in my collection?"*. This answers the question that
comes just before it: the user is reading or writing something and is not sure the sentence is
right.

Design notes (the parts that are decisions, not taste):

* **One card per fix, and the reason behind a button** — see :mod:`.fix_list`.
* **Two registers, and switching re-asks.** The same sentence is wrong in different ways
  depending on whether it is being said or written, so spoken and written are different
  questions with different right answers. omnia remembers each, so switching back costs nothing
  after the first of each.
* **Green, where the lookup panel is blue.** They open from the same pill over the same
  selection and answer different questions; a glance has to be enough to tell them apart.
* **The rewrite is shown marked, and copied plain.** What the user wants on the clipboard is a
  sentence they can paste; markers pasted into an email are worse than no button at all.

Every decision about *what* to show is omnia's (see :mod:`omnia_desktop_clipper.lookup.phrase_check`),
and every decision about *when* — which answer is still wanted, which explanation is open — is
made in :mod:`omnia_desktop_clipper.lookup.phrase_check.correction_state`, which has no Qt in it and is
tested without one. This module renders.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...lookup.phrase_check import (
    MODE_TOOLTIPS,
    MODES,
    Correction,
    CorrectionState,
    mode_label,
    rich_rewrite,
)
from ..answer_panel import AnswerPanel
from .fix_list import FixList

_WIDTH = 440


class CorrectionPanel(AnswerPanel):
    """A frameless, focusable panel showing what omnia says about a phrase."""

    _state: CorrectionState

    def __init__(
        self,
        on_check: Optional[Callable[[str, str, bool], None]] = None,
        on_save: Optional[Callable[[str, str], None]] = None,
    ) -> None:
        """Build the (reusable, singleton) panel.

        Args:
            on_check: ``(phrase, mode, refresh)`` asking omnia to correct the phrase, OFF the
                UI thread. The answer comes back through :meth:`apply_correction` /
                :meth:`report_failure` rather than a callback, because a request started here
                (the register toggle) and one started outside it land the same way.
            on_save: ``(phrase, mode)`` asking omnia to keep this correction as a note, OFF the
                UI thread. ``None`` hides the button. The answer comes back through
                :meth:`report_saved`.
        """
        super().__init__(_WIDTH, CorrectionState(), action_style="correctAction")
        self._on_check = on_check
        self._on_save = on_save
        self._save_button: Optional[QPushButton] = None
        self._fix_list = FixList(on_toggle=self._toggle_explanation)

    # -- states --------------------------------------------------------------------------

    def start(self, phrase: str, position: tuple[int, int], mode: str = "") -> int:
        """Show the panel immediately in a waiting state, and return the request's ticket.

        The caller passes the ticket back with the answer, so an answer to a request the user
        has moved on from can be dropped rather than drawn over the one they are reading.
        """
        ticket = self._state.start(phrase, mode)
        self._open(position)
        return ticket

    def apply_correction(self, ticket: int, correction: Correction) -> None:
        """Show an answer, if it is still the one being waited for."""
        if not self._state.accept(ticket, correction):
            return
        self._redraw()

    # -- rendering -----------------------------------------------------------------------

    def _forget_content(self) -> None:
        super()._forget_content()
        self._save_button = None

    def _render(self) -> None:
        """Draw whichever state the panel is in."""
        self._clear()
        self._body.addWidget(self._header())
        if self._state.error:
            self._body.addWidget(self._message(self._state.error))
            return
        correction = self._state.correction
        if correction is None:
            self._body.addWidget(self._message("Checking…"))
            return
        # The APPROVAL first. It is the success path of the feature — "your sentence is fine" —
        # and it was being swallowed by the empty-payload guard below, so a correct sentence was
        # reported as though the backend had misbehaved.
        if correction.already_good and not correction.has_changes:
            good = QLabel(
                f"This reads correctly as {mode_label(self._state.mode).lower()}. "
                "Nothing to change."
            )
            good.setObjectName("correctGood")
            good.setWordWrap(True)
            self._body.addWidget(good)
            # Only when there is one. An approval whose rewrite is the original echoed back has
            # a sentence to show; one without is still an approval, just a quieter one.
            if correction.rewritten:
                self._body.addWidget(self._final(correction))
            return
        if not correction.rewritten and not correction.has_changes:
            # Neither a correction nor an approval: omnia answered with a shape that carries
            # nothing to show. Saying so beats an empty scroll area under a "CORRECTED" heading
            # with nothing under it, which reads as the panel being broken.
            self._body.addWidget(
                self._message("Omnia did not return a correction for that phrase.")
            )
            return
        self._body.addWidget(
            self._fix_list.build(correction, self._state.open_explanations)
        )
        self._body.addWidget(self._final(correction))

    def _header(self) -> QWidget:
        """The title and the register toggle."""
        band = QFrame()
        band.setObjectName("correctBand")
        row = QHBoxLayout(band)
        row.setContentsMargins(11, 9, 11, 9)
        row.setSpacing(8)
        title = QLabel("Correction")
        title.setObjectName("lookupTitle")
        row.addWidget(title, 1)
        for mode in MODES:
            button = QPushButton(mode_label(mode))
            active = mode == self._state.mode
            button.setObjectName("correctActive" if active else "correctAction")
            button.setToolTip(MODE_TOOLTIPS.get(mode, ""))
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _checked=False, m=mode: self._switch(m))
            row.addWidget(button)
        return band

    def _final(self, correction: Correction) -> QWidget:
        """The rewritten phrase, with the changed words marked, and a Copy button."""
        holder = QWidget()
        column = QVBoxLayout(holder)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(6)

        head = QHBoxLayout()
        head.setSpacing(8)
        label = QLabel("CORRECTED")
        label.setObjectName("fixKind")
        head.addWidget(label, 1)
        # Only when there is something to put on the clipboard. A button that does nothing and
        # says nothing is worse than no button — and a payload without a rewrite is reachable
        # from an older or a broken omnia even though the current one always sends it (its
        # parser refuses an answer with no rewritten sentence).
        if correction.rewritten:
            # Drawn from STATE, not relabelled after the click: this panel redraws for its own
            # reasons and a label written onto a widget is wiped by the next one.
            if self._on_save is not None:
                kept = self._state.is_saved
                saving = self._state.saving and not kept
                # All three labels come from STATE. "Saved" always did; "Saving…" did not, and
                # that was the hole — `_clear()` destroys this button on every redraw, so
                # opening an explanation mid-save rebuilt it as an enabled "Save to Anki" and
                # the next press wrote a second note.
                save = QPushButton(
                    "Saved" if kept else "Saving…" if saving else "Save to Anki"
                )
                save.setObjectName("correctActive" if kept else "correctAction")
                save.setEnabled(not kept and not saving)
                save.setCursor(Qt.CursorShape.PointingHandCursor)
                save.clicked.connect(self._save)
                head.addWidget(save)
                self._save_button = save
            head.addWidget(self._build_copy_button())
        column.addLayout(head)

        text = QLabel(rich_rewrite(correction))
        text.setObjectName("correctedText")
        text.setTextFormat(Qt.TextFormat.RichText)
        text.setWordWrap(True)
        text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        column.addWidget(text)
        # Beside the correction, never instead of it. A failed save leaves a perfectly good
        # correction on screen — routing it through `_state.error` made `_render` return before
        # drawing the fixes, the rewrite, Copy, or the button to try again with.
        if self._state.save_error:
            said = QLabel(self._state.save_error)
            said.setObjectName("correctWarn")
            said.setWordWrap(True)
            column.addWidget(said)
        elif self._state.saved:
            said = QLabel(self._state.saved)
            said.setObjectName("correctGood")
            said.setWordWrap(True)
            column.addWidget(said)
        return holder

    # -- actions -------------------------------------------------------------------------

    def _switch(self, mode: str) -> None:
        """Check the same phrase as the other register.

        A fresh request, not a re-render: the two are different questions, and omnia keys its
        cache on the register, so switching back and forth costs one request each and then
        nothing.
        """
        if not self._state.wants(mode) or self._on_check is None:
            return
        ticket = self._state.start(self._state.phrase, mode)
        self._redraw()
        _ = ticket  # the panel already holds it; the service answers through apply_correction
        self._on_check(self._state.phrase, mode, False)

    def _toggle_explanation(self, index: int) -> None:
        self._state.toggle_explanation(index)
        self._redraw()

    def _save(self) -> None:
        """Ask omnia to keep this correction as a note.

        The phrase is sent, not the correction: omnia looks it up again (a cache hit) and builds
        the note itself, which keeps note content out of this process's hands entirely.
        """
        # `save_pending`, not `is_saved`: `is_saved` only becomes true when the ANSWER lands,
        # and the window before that is exactly when a redraw used to re-arm the button.
        if (
            self._on_save is None
            or self._state.correction is None
            or self._state.save_pending
        ):
            return
        self._state.saving_now()
        self._redraw()
        self._on_save(self._state.phrase, self._state.mode)

    def report_saved(self, ticket: int, summary: str) -> None:
        """Show that the correction was kept, if it is still the one on screen.

        Guarded by the ticket like every other answer: the note is written either way, and this
        only decides whether anyone is told. Drawing into a panel the user has moved on from
        would put "Saved" over somebody else's sentence.
        """
        if ticket != self._state.ticket:
            return
        self._state.keep(summary)
        self._redraw()

    def report_save_failed(self, ticket: int, message: str) -> None:
        """Show why a save did not happen, beside the correction, and let it be tried again.

        NOT through ``_state.error``: that channel means "there is no correction", and ``_render``
        returns on it before drawing anything else. A save failing is not a correction failing —
        the fixes, the rewrite and the Save button all have to survive it, or "tried again" is
        not something the user can do.
        """
        if ticket != self._state.ticket:
            return
        self._state.save_failed(message)
        self._redraw()

    def _copy_text(self) -> str:
        """The rewrite, not the marked-up version: markers pasted into an email are worse than
        no button at all."""
        correction = self._state.correction
        return correction.rewritten if correction is not None else ""
