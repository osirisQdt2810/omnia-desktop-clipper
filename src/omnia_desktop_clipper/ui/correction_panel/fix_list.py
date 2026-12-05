"""The correction panel's list of fixes: one card per fix, and its reason behind a button.

"Your sentence should be X" teaches nothing, and one paragraph explaining six unrelated problems
is read by nobody. So each change is its own card, struck through and replaced, with its kind;
the reason arrived with the answer and is merely hidden, so opening it is a redraw, never a
request.
"""

from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ...lookup.phrase_check import Correction, Fix


class FixList:
    """Builds the scrolling list of fix cards for a correction."""

    def __init__(self, on_toggle: Callable[[int], None]) -> None:
        """Initialise the builder.

        Args:
            on_toggle: Called with a fix's index when its "Why?" / "Hide" button is pressed.
        """
        self._on_toggle = on_toggle

    def build(self, correction: Correction, open_explanations: set[int]) -> QWidget:
        """One card per fix, scrolling when there are more than fit."""
        holder = QWidget()
        column = QVBoxLayout(holder)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(8)
        for index, fix in enumerate(correction.visible_fixes):
            column.addWidget(self._card(index, fix, index in open_explanations))
        # Said out loud rather than silently cut: a list that stops without explanation reads as
        # omnia having found that many, and the rest are on the card.
        if correction.hidden_fixes:
            count = correction.hidden_fixes
            more = QLabel(
                f"{count} more {'fix' if count == 1 else 'fixes'} — "
                "all of them are kept if you save this."
            )
            more.setObjectName("lookupSubtitle")
            more.setWordWrap(True)
            column.addWidget(more)
        column.addStretch(1)

        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setWidget(holder)
        # Bounded so a phrase with a dozen fixes scrolls INSIDE the panel rather than pushing
        # the rewrite — the thing the user most wants to see — off the bottom of the screen.
        area.setMaximumHeight(300)
        return area

    def _card(self, index: int, fix: Fix, is_open: bool) -> QWidget:
        """One change, its kind, and its reason behind a button."""
        card = QFrame()
        card.setObjectName("fixCard")
        column = QVBoxLayout(card)
        column.setContentsMargins(11, 9, 11, 10)
        column.setSpacing(6)

        change = QHBoxLayout()
        change.setSpacing(6)
        before = QLabel(fix.before)
        before.setObjectName("fixBefore")
        before.setWordWrap(True)
        # Struck through, so "this was wrong" is visible without reading the colour — which a
        # colour-blind reader cannot do, and which is the only other thing marking it.
        font = before.font()
        font.setStrikeOut(True)
        before.setFont(font)
        change.addWidget(before)
        arrow = QLabel("→")
        arrow.setObjectName("fixArrow")
        change.addWidget(arrow)
        after = QLabel("(removed)" if fix.is_deletion else fix.after)
        after.setObjectName("fixAfter")
        after.setWordWrap(True)
        change.addWidget(after, 1)
        column.addLayout(change)

        meta = QHBoxLayout()
        meta.setSpacing(8)
        if fix.kind:
            kind = QLabel(fix.kind)
            kind.setObjectName("fixKind")
            meta.addWidget(kind)
        meta.addStretch(1)
        if fix.why:
            button = QPushButton("Hide" if is_open else "Why?")
            button.setObjectName("correctAction")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _checked=False, i=index: self._on_toggle(i))
            meta.addWidget(button)
        column.addLayout(meta)

        if fix.why and is_open:
            why = QLabel(fix.why)
            why.setObjectName("fixWhy")
            why.setWordWrap(True)
            column.addWidget(why)
        return card
