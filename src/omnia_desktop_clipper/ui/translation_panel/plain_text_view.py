"""Selectable plain text that is as tall as it needs to be, and scrolls past a limit."""

from __future__ import annotations

import math

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QTextDocument, QTextOption
from PyQt6.QtWidgets import QFrame, QPlainTextEdit

_FONT_PX = 14


class PlainTextView(QPlainTextEdit):
    """Read-only text, never interpreted as markup, sized to its content.

    A ``QPlainTextEdit`` rather than a label: it wraps text without spaces (Chinese, Japanese,
    Thai, a long address) and copies a selection as plain text.
    """

    def __init__(self, text: str, width: int, max_height: int) -> None:
        """Build the view.

        Args:
            text: The text, line breaks included.
            width: The width it will be shown at, in pixels.
            max_height: The height past which it scrolls.
        """
        super().__init__()
        self.setObjectName("translationText")
        self.setReadOnly(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        font = self.font()
        font.setPixelSize(_FONT_PX)
        self.setFont(font)
        self._document().setDocumentMargin(0)
        self.setPlainText(text)
        self.setFixedHeight(min(self._height_of(text, width), max_height))

    def _document(self) -> QTextDocument:
        document = self.document()
        assert document is not None  # a text edit always has one
        return document

    def _height_of(self, text: str, width: int) -> int:
        """How tall ``text`` is when wrapped to ``width``.

        Measured on a document of its own: the widget's is laid out only once it is on screen,
        and the panel needs the height before that.
        """
        document = QTextDocument()
        document.setDocumentMargin(0)
        document.setDefaultFont(self.font())
        option = QTextOption()
        option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        document.setDefaultTextOption(option)
        document.setPlainText(text)
        document.setTextWidth(width)
        # One pixel over: a view a fraction too short would offer to scroll.
        return math.ceil(document.size().height()) + 1
