"""The scrollable list of a note's fields — each with its generate button — and its row handles.

* **Ordering, not hiding.** omnia ranks and triages the fields, but everything it sends is
  rendered, the empty ones included; a wrong guess about importance costs a scroll, never data.
* **Readable AND fixable.** Every field carries a generate button. A field omnia cannot generate
  keeps its button: its tooltip carries the reason, which is the thing worth knowing.

A generate answer arrives tens of seconds later, into a list the user is still reading, so the
rows are kept as handles and one row is replaced in place — leaving the scroll position, the
other rows and any field still spinning exactly as they were.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from html import escape
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QAbstractScrollArea,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ...lookup.regeneration import RegenerationState
from ...lookup.search import LookupCardView, LookupFieldView
from ..style import theme
from .media_blocks import MediaBlocks

_FADE_HEIGHT = 26  # px of gradient at the bottom of a scrolling field list
_CAPTION_GAP = 7  # px between a field's caption and its value
# What the generate controls SAY, and whether they can be pressed, is decided in
# lookup/regeneration — this file only draws it.
_GENERATE_WIDTH = 28  # px; a fixed width keeps the glyph and the spinner frames aligned


@dataclass
class _FieldRow:
    """One field's row: the widget in the list, and the button that regenerates it."""

    widget: QWidget
    button: Optional[QPushButton] = None


def _leaded(text: str) -> str:
    """Wrap ``text`` so the label renders with real line spacing.

    Qt style sheets have no ``line-height`` for a ``QLabel``, and the default leading makes
    wrapped prose look cramped and crude. A rich-text wrapper is the only way to set it, so the
    text is escaped and put inside a div that carries the leading.
    """
    # Newlines are meaningful: omnia keeps the author's <br> structure (a "Phrasal Verb" field
    # is one entry per line), and rich text would otherwise swallow them.
    body = escape(text).replace("\n", "<br>")
    return f'<div style="line-height:148%">{body}</div>'


class FieldList:
    """Builds a note's field list and redraws single rows of it as their answers land."""

    def __init__(
        self,
        *,
        regen: RegenerationState,
        media: MediaBlocks,
        frame: Callable[[], str],
        on_generate: Optional[Callable[[int, list[str]], None]],
    ) -> None:
        """Initialise the builder.

        Args:
            regen: What may be generated, what is running, and what omnia said about the rest.
            media: Builds a field's audio and image controls.
            frame: The spinner frame every running control currently shares.
            on_generate: ``(note_id, [field])`` when a field's button is pressed. ``None`` hides
                the generate buttons entirely.
        """
        self._regen = regen
        self._media = media
        self._frame = frame
        self._on_generate = on_generate
        #: Whether omnia's Regenerate switch for this app is on; off hides every field's button.
        self.offer_generate = True
        self._rows: dict[str, _FieldRow] = {}
        self._layout: Optional[QVBoxLayout] = None
        self._reposition_fade: Optional[Callable[[], None]] = None

    @property
    def built(self) -> bool:
        """Whether a field list is on screen to redraw rows of."""
        return self._layout is not None

    def forget(self) -> None:
        """Drop the handles: the list they point into is about to be destroyed."""
        self._rows = {}
        self._layout = None
        self._reposition_fade = None

    def build(self, card: LookupCardView) -> QScrollArea:
        """The scrollable field list — everything omnia sent, in its chosen order.

        "Everything" includes the fields that are EMPTY. They used to be left out, which hid
        precisely the rows worth acting on: a field nobody ever filled is the first thing the
        user wants to generate, and it cannot be asked for if it is not on screen.
        """
        inner = QWidget()
        layout = QVBoxLayout(inner)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(9)
        self._layout = layout
        self._rows = {}
        for field in card.fields:
            row = self._block(card, field)
            self._rows[field.name] = row
            layout.addWidget(row.widget)

        area = QScrollArea()
        area.setWidget(inner)
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        # Size to the fields, so a short card is a short panel instead of a tall one with dead
        # space; the panel's own max height is what turns a long card into a scrolling one.
        area.setSizeAdjustPolicy(QAbstractScrollArea.SizeAdjustPolicy.AdjustToContents)
        self._install_bottom_fade(area)
        return area

    def redraw(self, card: LookupCardView, names: Iterable[str]) -> None:
        """Replace the named rows in place from ``card`` and the current regeneration state."""
        if self._layout is None:
            return
        by_name = {field.name: field for field in card.fields}
        for name in names:
            row = self._rows.get(name)
            field = by_name.get(name)
            if row is None or field is None:
                continue
            replacement = self._block(card, field)
            self._layout.replaceWidget(row.widget, replacement.widget)
            row.widget.setParent(None)
            row.widget.deleteLater()
            replacement.widget.show()
            self._rows[name] = replacement

    def spin(self, names: Iterable[str], frame: str) -> None:
        """Advance the spinner on the named rows' buttons to ``frame``."""
        for name in names:
            row = self._rows.get(name)
            if row is not None and row.button is not None:
                row.button.setText(frame)

    def reposition_fade(self) -> None:
        """Re-place the bottom gradient after the panel has been resized."""
        if self._reposition_fade is not None:
            self._reposition_fade()

    def _install_bottom_fade(self, area: QScrollArea) -> None:
        """Fade the last visible field into the background when the list scrolls.

        A long note is clipped mid-card at the scroll boundary, which reads as broken rather
        than as "there is more". A gradient to the panel's own background says it softly, and
        it hides itself when everything already fits.
        """
        colors = theme.palette()
        fade = QFrame(area.viewport())
        fade.setObjectName("scrollFade")
        fade.setFixedHeight(_FADE_HEIGHT)
        fade.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        fade.setStyleSheet(
            "QFrame#scrollFade { border: none; background: qlineargradient("
            "x1:0, y1:0, x2:0, y2:1,"
            f" stop:0 {theme.rgba(colors.bg, 0.0)}, stop:1 {theme.rgba(colors.bg, 1.0)}); }}".replace(
                "}}", "}"
            )
        )

        def reposition() -> None:
            viewport = area.viewport()
            fade.setGeometry(
                0, viewport.height() - _FADE_HEIGHT, viewport.width(), _FADE_HEIGHT
            )
            bar = area.verticalScrollBar()
            # Nothing to scroll, or already at the end -> no "more below" to hint at.
            fade.setVisible(bar.maximum() > 0 and bar.value() < bar.maximum() - 2)
            fade.raise_()

        area.verticalScrollBar().valueChanged.connect(reposition)
        area.verticalScrollBar().rangeChanged.connect(reposition)
        self._reposition_fade = reposition

    def _block(self, card: LookupCardView, field: LookupFieldView) -> _FieldRow:
        """One field: its name and generate button, the value (or a media badge), any status."""
        holder = QFrame()
        holder.setObjectName("fieldCard")
        layout = QVBoxLayout(holder)
        layout.setContentsMargins(10, 8, 10, 9)
        # The caption and its value need visible air between them; sitting nearly flush made the
        # pair read as one block.
        layout.setSpacing(_CAPTION_GAP)
        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        name = QLabel(field.name)
        name.setObjectName("fieldName")
        head.addWidget(name, 1)
        button = self._generate_button(card, field)
        if button is not None:
            head.addWidget(button, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(head)
        if field.text:
            value = QLabel(_leaded(field.text))
            value.setObjectName("fieldText")
            value.setWordWrap(True)
            value.setTextFormat(Qt.TextFormat.RichText)
            value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            layout.addWidget(value)
        else:
            # Media-only field: say what it holds instead of rendering raw markup...
            bits = []
            if field.audio and not self._media.available:
                bits.append(f"🔊 {len(field.audio)} audio")
            if field.images and not self._media.available:
                bits.append(f"🖼 {len(field.images)} image")
            if bits:
                badge = QLabel("  ".join(bits))
                badge.setObjectName("lookupSubtitle")
                layout.addWidget(badge)
            elif not field.images and not field.audio:
                # A field with nothing in it. This used to read "—", which was written for a
                # case that could not happen (omnia omitted empty fields) and now happens
                # constantly — and a dash next to a generate button reads like a fault rather
                # than like an invitation.
                badge = QLabel("Empty")
                badge.setObjectName("lookupSubtitle")
                layout.addWidget(badge)
        # ...but media is worth having, so offer to fetch it (a round-trip to Anki, so it
        # happens on demand rather than for every field of every result).
        if field.audio and self._media.available:
            layout.addWidget(self._media.audio_block(field.audio))
        if field.images and self._media.available:
            layout.addWidget(self._media.image_block(field.images))
        status = self._regen.status(card.note_id, field.name)
        if status:
            line = QLabel(status)
            line.setObjectName("fieldStatus")
            line.setWordWrap(True)
            layout.addWidget(line)
        return _FieldRow(widget=holder, button=button)

    def _generate_button(
        self, card: LookupCardView, field: LookupFieldView
    ) -> Optional[QPushButton]:
        """The small button at the head of a field row, or ``None`` when the seam is absent.

        What it says, and whether it can be pressed, is decided by
        :class:`~omnia_desktop_clipper.lookup.regeneration.RegenerationState`; this only
        draws it.
        """
        if self._on_generate is None or not self.offer_generate:
            return None
        state = self._regen.field_control(card.note_id, field, self._frame())
        button = QPushButton(state.label)
        button.setObjectName("fieldGenerate")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setFixedWidth(_GENERATE_WIDTH)
        button.setToolTip(state.tooltip)
        button.setEnabled(state.enabled)
        if state.enabled:
            on_generate = self._on_generate
            button.clicked.connect(
                lambda _checked=False, name=field.name: on_generate(
                    card.note_id, [name]
                )
            )
        return button
