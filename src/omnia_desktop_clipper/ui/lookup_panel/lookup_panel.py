"""The lookup panel: what the magnifier opens — the card Anki already has for a word.

This module is the panel's controller: its states (loading, error, not found, found), the
switcher between matched notes, and the regeneration round-trip — start a field, spin, fold the
answer in when it lands. The pieces it draws with live beside it: :mod:`.card_header` (the word
and its scheduling), :mod:`.field_list` (the fields and their generate buttons),
:mod:`.media_blocks` (audio and images on demand), and :mod:`.panel_state` (which result and
which note are on screen, with no Qt). The window behaviour — anchored at the cursor, fading in,
dismissed by Esc or a click elsewhere — is :class:`~omnia_desktop_clipper.ui.popover.Popover`'s.

**Readable AND fixable.** Every field carries a generate button, and the note carries a
"Generate all", so the answer to an empty or stale field is here rather than "open Anki and
find the note".

Rendering only — every decision about *what* to show, and about what may be generated, is made
by omnia's word-lookup plugin and arrives display-ready (see
:mod:`omnia_desktop_clipper.lookup.search`).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Optional

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from ...lookup.regeneration import SPIN_FRAMES, GenerateOutcome, RegenerationState
from ...lookup.search import LookupCardView, LookupView
from ..popover import Popover
from .card_header import CardHeader
from .field_list import FieldList
from .media_blocks import MediaBlocks, MediaRequest
from .panel_state import LookupPanelState

_WIDTH = 420
# The spinner's pace. What the controls SAY, and whether they can be pressed, is decided in
# lookup/regeneration — this file only draws it.
_SPIN_MS = 220


class LookupPanel(Popover):
    """A frameless, focusable panel showing what Anki already knows about a word."""

    def __init__(
        self,
        on_add: Optional[Callable[[], None]] = None,
        on_open_in_anki: Optional[Callable[[int], None]] = None,
        request_media: Optional[MediaRequest] = None,
        on_generate: Optional[Callable[[int, Optional[list[str]]], None]] = None,
    ) -> None:
        """Build the (reusable, singleton) panel.

        Args:
            on_add: Called when the user chooses to add the word from the "not found" state.
            on_open_in_anki: Called with a note id to reveal it in Anki's browser.
            request_media: ``(filename, on_ready)`` fetching a media file OFF the UI thread and
                calling ``on_ready(bytes | None)`` back on it. ``None`` disables image viewing.
            on_generate: ``(note_id, field_names | None)`` asking omnia to regenerate those
                fields (``None`` = the whole note), OFF the UI thread. The answer comes back
                through :meth:`apply_generation` / :meth:`report_generation_failure`, not
                through a callback, because one request can answer about many fields at once.
                ``None`` hides the generate controls entirely.
        """
        super().__init__(_WIDTH)
        self._on_add = on_add
        self._on_open_in_anki = on_open_in_anki
        self._on_generate = on_generate
        # The whole result plus which of its notes is on screen, so the switcher can re-render
        # a different note without asking omnia again.
        self._state = LookupPanelState()
        # What may be regenerated, what is running, and what omnia said about the rest. Kept in
        # a Qt-free object so those rules are testable without a QApplication.
        self._regen = RegenerationState()
        self._header = CardHeader(on_switch=self._switch_to)
        self._fields = FieldList(
            regen=self._regen,
            media=MediaBlocks(request_media),
            frame=self._frame,
            on_generate=self._start_generation if on_generate is not None else None,
        )
        self._generate_all: Optional[QPushButton] = None
        # What omnia's Clippers page lets this app offer: "Add to Anki" and regenerating.
        self._offer_add = True
        self._offer_generate = True
        # ONE timer drives every spinner on screen. A timer per row would have to be started,
        # stopped and destroyed with each row — which is exactly where such things get left
        # running after the widget they were animating is gone.
        self._spin_frame = 0
        self._spin_timer = QTimer(self)
        self._spin_timer.setInterval(_SPIN_MS)
        self._spin_timer.timeout.connect(self._tick_spinner)

    # -- states --------------------------------------------------------------------------

    def set_offers(self, *, add_note: bool, regenerate: bool) -> None:
        """What omnia's switches let the panel offer: "Add to Anki", and regenerating.

        Takes effect from the next answer drawn; a panel already open keeps what it shows.
        """
        self._offer_add = add_note
        self._offer_generate = regenerate
        self._fields.offer_generate = regenerate

    def show_loading(self, word: str, position: tuple[int, int]) -> None:
        """Show the panel immediately in a loading state, so the click feels instant."""
        self._state.word = word
        # A new lookup discards any regeneration still in flight (the service drops its answer),
        # so let the spinner stop here rather than tick on for a note that has left the screen.
        self._regen.reset(allowed=False)
        self._sync_spinner()
        self._render_message(f"Looking up “{word}”…", "Searching your collection.")
        self._present(position)

    def show_error(self, word: str, message: str, position: tuple[int, int]) -> None:
        """Show that the lookup could not run (Anki closed, plugin disabled, timeout)."""
        self._state.word = word
        self._render_message("Lookup unavailable", message)
        self._present(position)

    def show_result(self, view: LookupView, position: tuple[int, int]) -> None:
        """Show the lookup outcome: the matching card(s), or a clear "not found" state."""
        self._state.show(view, position)
        # A new lookup is a new set of notes; the service has already dropped any regeneration
        # still in flight for the old ones, so their spinners and reasons go with them.
        self._regen.reset(view.can_regenerate, view.regenerate_reason)
        self._sync_spinner()
        if not view.found:
            self._render_not_found(view.word)
        else:
            self._render_cards(view, 0)
        self._present(position)

    def _switch_to(self, index: int) -> None:
        """Show another matched note without re-querying (the result is already in hand)."""
        if not self._state.switch_to(index) or self._state.view is None:
            return
        self._render_cards(self._state.view, index)
        self._present(self._state.position, fresh=False)

    # -- rendering -----------------------------------------------------------------------

    def _forget_content(self) -> None:
        # The field rows and the footer button are about to be destroyed, and a handle to a
        # deleted widget is how a late generate answer becomes a crash.
        self._fields.forget()
        self._generate_all = None

    def _on_geometry_settled(self) -> None:
        self._fields.reposition_fade()

    def _render_message(self, title: str, subtitle: str) -> None:
        self._clear()
        heading = QLabel(title)
        heading.setObjectName("lookupTitle")
        heading.setWordWrap(True)
        self._body.addWidget(heading)
        detail = QLabel(subtitle)
        detail.setObjectName("lookupSubtitle")
        detail.setWordWrap(True)
        self._body.addWidget(detail)

    def _render_not_found(self, word: str) -> None:
        """The "no card for this word" state — and the obvious next action: add it."""
        self._clear()
        heading = QLabel(f"“{word}”")
        heading.setObjectName("lookupTitle")
        heading.setWordWrap(True)
        self._body.addWidget(heading)
        detail = QLabel("No card for this word in your collection yet.")
        detail.setObjectName("lookupSubtitle")
        detail.setWordWrap(True)
        self._body.addWidget(detail)
        if self._on_add is not None and self._offer_add:
            row = QHBoxLayout()
            row.addStretch(1)
            button = QPushButton("Add to Anki")
            button.setObjectName("lookupAction")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(self._handle_add)
            row.addWidget(button)
            holder = QWidget()
            holder.setLayout(row)
            self._body.addWidget(holder)

    def _render_cards(self, view: LookupView, index: int = 0) -> None:
        self._clear()
        card = view.cards[index]

        self._body.addWidget(self._header.band(card, view))
        if len(view.cards) > 1:
            self._body.addWidget(self._header.switcher(view, index))
        self._body.addWidget(self._fields.build(card), 1)

        actions = self._action_row(card)
        if actions is not None:
            self._body.addWidget(actions)

    def _action_row(self, card: LookupCardView) -> Optional[QWidget]:
        """The footer: regenerate the whole note on the left, open it in Anki on the right."""
        generate = self._on_generate is not None and self._offer_generate
        if not generate and self._on_open_in_anki is None:
            return None
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        if generate:
            self._generate_all = self._generate_all_button(card)
            self._sync_generate_all(card)
            row.addWidget(self._generate_all)
        row.addStretch(1)
        if self._on_open_in_anki is not None:
            button = QPushButton("Open in Anki")
            button.setObjectName("lookupAction")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda: self._handle_open(card.note_id))
            row.addWidget(button)
        holder = QWidget()
        holder.setLayout(row)
        return holder

    def _generate_all_button(self, card: LookupCardView) -> QPushButton:
        """The footer's "Generate all": every field of the shown note, whatever its state.

        It runs to completion — a field that cannot be generated reports its reason and the
        rest still run — because the request names the note, not a field, and omnia answers
        about each field separately. :meth:`_sync_generate_all` fills in the label, tooltip and
        enabled state, here and on every later change.
        """
        button = QPushButton()
        button.setObjectName("lookupAction")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(lambda: self._start_generation(card.note_id, None))
        return button

    # -- regeneration --------------------------------------------------------------------

    def _start_generation(self, note_id: int, fields: Optional[list[str]]) -> None:
        """Mark the fields as running, redraw them, and ask omnia; the answer arrives later."""
        if (
            self._on_generate is None
            or not self._offer_generate
            or not self._regen.allowed
        ):
            return
        card = self._state.card(note_id)
        if card is None:
            return
        # "Generate all" spins every VISIBLE field but asks omnia for the whole note, and omnia
        # answers only about fields it can generate — a Source or Notes field with no rule is
        # never mentioned. Flagging the difference here is what stops those rows reporting a
        # failure that did not happen.
        started = self._regen.start(
            note_id,
            [f.name for f in card.fields] if fields is None else fields,
            explicit=fields is not None,
        )
        if not started:
            return
        self._refresh(note_id, started)
        self._on_generate(note_id, fields)

    def apply_generation(self, note_id: int, outcome: object) -> None:
        """Fold a ``/generate`` answer into the panel that is open — no re-query, no reopening.

        Applied to whichever matched note it names, even when the switcher has since moved to
        another one: the data is right either way, and the rows are only redrawn while that
        note is the one on screen. An answer for a note this panel never showed is dropped.

        Args:
            note_id: The note the answer is about.
            outcome: A :class:`~omnia_desktop_clipper.lookup.regeneration.GenerateOutcome`
                (typed ``object`` because it crosses a Qt signal).
        """
        if not isinstance(outcome, GenerateOutcome):
            return
        if not self._state.apply(note_id, outcome):
            return
        self._refresh(note_id, self._regen.finish(note_id, outcome))

    def report_generation_failure(
        self, note_id: int, message: str, names: Iterable[str] = ()
    ) -> None:
        """Show why a request could not run, on the fields IT asked for.

        ``names`` empty means it asked for the whole note, so everything still waiting on that
        note is settled. Naming them matters when two requests are out at once: a failure of
        one must not stop the spinner on a field the other is still generating.
        """
        self._refresh(note_id, self._regen.fail(note_id, message, names))

    def _refresh(self, note_id: int, names: Iterable[str]) -> None:
        """Rebuild the named rows (and the footer) from the panel's current state."""
        self._sync_spinner()
        wanted = list(names)
        card = self._state.shown_card()
        if card is None or card.note_id != note_id or not self._fields.built:
            return  # the state is kept; the rows belong to a note that is not on screen
        self._fields.redraw(card, wanted)
        self._sync_generate_all(card)
        if wanted and self.isVisible() and self.isActiveWindow():
            # Re-measure: a generated field is usually taller than the "Empty" it replaced.
            #
            # Only while this panel is the ACTIVE window. _present takes focus, and this runs
            # when an answer lands — up to minutes after the click. On the platforms where
            # WindowDeactivate does not reliably hide the panel, re-presenting would yank focus
            # out of whatever the user has since started typing in. Skipping it costs nothing
            # worse than a taller field having to be scrolled to.
            self._present(self._state.position, fresh=False)

    def _sync_generate_all(self, card: LookupCardView) -> None:
        """Keep the footer button in step: disabled, and spinning, while the note is running."""
        button = self._generate_all
        if button is None:
            return
        state = self._regen.note_control(card.note_id, self._frame())
        button.setText(state.label)
        button.setToolTip(state.tooltip)
        button.setEnabled(state.enabled)

    def _sync_spinner(self) -> None:
        """Run the shared spinner timer only while something is actually generating."""
        busy = self._regen.anything_running()
        if busy and not self._spin_timer.isActive():
            self._spin_timer.start()
        elif not busy and self._spin_timer.isActive():
            self._spin_timer.stop()

    def _frame(self) -> str:
        """The spinner frame every running control on screen currently shares."""
        return SPIN_FRAMES[self._spin_frame]

    def _tick_spinner(self) -> None:
        """Advance that one frame."""
        self._spin_frame = (self._spin_frame + 1) % len(SPIN_FRAMES)
        card = self._state.shown_card()
        if card is None:
            return
        self._fields.spin(self._regen.running(card.note_id), self._frame())
        self._sync_generate_all(card)

    # -- actions -------------------------------------------------------------------------

    def _handle_add(self) -> None:
        self.hide()
        if self._on_add is not None:
            self._on_add()

    def _handle_open(self, note_id: int) -> None:
        if self._on_open_in_anki is not None:
            self._on_open_in_anki(note_id)
