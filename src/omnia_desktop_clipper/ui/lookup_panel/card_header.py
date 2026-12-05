"""The top of a found card: the word, its scheduling state, and the switcher between matches.

**State first.** The scheduling pill (new / learning / review + interval, reps, lapses) is the
answer to "do I already know this?", so it sits next to the word rather than buried below.
"""

from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...lookup.search import LookupCardView, LookupView
from ..style import theme
from ..style.flow_layout import flow_widget


class CardHeader:
    """Builds the header band of a matched note, and the switcher when there are several."""

    def __init__(self, on_switch: Callable[[int], None]) -> None:
        """Initialise the builder.

        Args:
            on_switch: Called with the index of the matched note the user stepped to.
        """
        self._on_switch = on_switch

    def band(self, card: LookupCardView, view: LookupView) -> QWidget:
        """The word, its state, and its scheduling as ONE band.

        Deck/interval/reps/lapses used to be a row of chips, which made the header and the note
        switcher two near-identical pill stripes with no hierarchy between them. They are now a
        single quiet line under the word, so the eye reads: word -> state -> details.
        """
        band = QFrame()
        band.setObjectName("headerBand")
        outer = QVBoxLayout(band)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(4)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        title = QLabel(card.title or view.word)
        title.setObjectName("lookupTitle")
        title.setWordWrap(True)
        top.addWidget(title, 1)
        top.addWidget(self._state_pill(card.state), 0, Qt.AlignmentFlag.AlignTop)
        holder = QWidget()
        holder.setLayout(top)
        outer.addWidget(holder)

        bits = []
        if card.interval_days:
            bits.append(f"{card.interval_days}d interval")
        if card.reps:
            bits.append(f"{card.reps} reviews")
        if card.lapses:
            bits.append(f"{card.lapses} lapses")
        if card.deck:
            bits.append(card.deck.split("::")[-1])
        if bits:
            meta = QLabel("  ·  ".join(bits))
            meta.setObjectName("metaLine")
            meta.setWordWrap(True)
            if card.deck:
                meta.setToolTip(card.deck)
            outer.addWidget(meta)
        return band

    def switcher(self, view: LookupView, index: int) -> QWidget:
        """One small button per matched note; the current one is highlighted.

        More than one note matched: the user steps between them instead of only ever seeing the
        top hit (the right note is not always the highest-ranked one).
        """
        holder, row = flow_widget(spacing=4)
        for position, card in enumerate(view.cards):
            label = card.title or card.note_type or f"note {card.note_id}"
            button = QPushButton(label if len(label) <= 22 else label[:21] + "…")
            # Segmented control, not chips: the active one is filled, the rest are outlined, so
            # this band cannot be mistaken for the header's information line.
            button.setObjectName("segmentActive" if position == index else "segment")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setToolTip(f"{card.note_type or 'note'} — {card.deck or 'no deck'}")
            if position != index:
                button.clicked.connect(
                    lambda _checked=False, target=position: self._on_switch(target)
                )
            row.addWidget(button)
        return holder

    @staticmethod
    def _state_pill(state: str) -> QLabel:
        """A small coloured pill naming the card's scheduling state."""
        label = QLabel(state.replace("relearning", "re-learning").title())
        color = theme.state_color(state)
        label.setStyleSheet(
            f"QLabel {{ background: {color}; color: white; border-radius: 8px;"
            f" padding: 2px 9px; font-size: 11px; font-weight: 600; }}"
        )
        return label
