"""What the lookup panel is showing — the result and which of its notes is on screen — with no Qt.

The panel keeps the whole lookup result so the switcher can step between matched notes without
asking omnia again, and so a regeneration answer that lands tens of seconds later can be folded
into the note it names even when the user has stepped to another one meanwhile. Those rules are
plain bookkeeping, so they live here and test without a QApplication.
"""

from __future__ import annotations

from typing import Optional

from ...lookup.regeneration import GenerateOutcome
from ...lookup.search import LookupCardView, LookupView


class LookupPanelState:
    """The lookup result on screen, which matched note is shown, and where the panel opened."""

    def __init__(self) -> None:
        self.word = ""
        self.view: Optional[LookupView] = None
        self.index = 0
        #: Where the gesture that opened this result happened; redraws anchor here.
        self.position: tuple[int, int] = (0, 0)

    def show(self, view: LookupView, position: tuple[int, int]) -> None:
        """Adopt a new result, starting at its top-ranked note."""
        self.word = view.word
        self.view = view
        self.index = 0
        self.position = position

    def switch_to(self, index: int) -> bool:
        """Show the matched note at ``index``; return whether there is one."""
        if self.view is None or not (0 <= index < len(self.view.cards)):
            return False
        self.index = index
        return True

    def shown_card(self) -> Optional[LookupCardView]:
        """The matched note currently rendered, or ``None`` when no result is on screen."""
        if self.view is None or not 0 <= self.index < len(self.view.cards):
            return None
        return self.view.cards[self.index]

    def index_of(self, note_id: int) -> Optional[int]:
        """Where ``note_id`` sits among the matched notes, or ``None`` if it is not one."""
        if self.view is None:
            return None
        for position, card in enumerate(self.view.cards):
            if card.note_id == note_id:
                return position
        return None

    def card(self, note_id: int) -> Optional[LookupCardView]:
        """The matched note with ``note_id``, or ``None``."""
        index = self.index_of(note_id)
        if index is None or self.view is None:
            return None
        return self.view.cards[index]

    def apply(self, note_id: int, outcome: GenerateOutcome) -> bool:
        """Fold a regeneration answer into the note it is about; return whether it was one of ours.

        Applied whichever note is on screen: the data is right either way. An answer for a note
        this result never contained is refused.
        """
        index = self.index_of(note_id)
        if index is None or self.view is None:
            return False
        self.view.cards[index] = outcome.applied_to(self.view.cards[index])
        return True
