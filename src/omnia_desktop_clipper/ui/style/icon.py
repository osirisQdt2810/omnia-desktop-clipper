"""The Omnia clipper app icon (a blue rounded square with a white "+").

Painted in Qt so the tray icon, the running dock icon, and the packaged ``.app`` icon all match
the web clipper's ``icon.svg`` (same ``#2d6cdf`` mark) — no image asset or SVG renderer needed.
"""

from __future__ import annotations

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

_BRAND_BLUE = (
    "#2d6cdf"  # the Omnia clipper mark blue (matches omnia-web-clipper icon.svg)
)


def plus_pixmap(size: int = 128) -> QPixmap:
    """Render the blue-rounded-square + white-"+" mark at ``size`` px (transparent background)."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    # Rounded blue square (radius ~20% of the side, matching the web icon's rx=26/128).
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(QColor(_BRAND_BLUE)))
    radius = size * 0.205
    painter.drawRoundedRect(QRectF(0, 0, size, size), radius, radius)

    # White "+" with rounded caps (stroke ~11% of the side, spanning the middle ~53%).
    pen = QPen(QColor("#ffffff"))
    pen.setWidthF(size * 0.11)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    lo, hi, mid = size * 0.235, size * 0.765, size / 2
    painter.drawLine(QPointF(mid, lo), QPointF(mid, hi))  # vertical
    painter.drawLine(QPointF(lo, mid), QPointF(hi, mid))  # horizontal
    painter.end()
    return pixmap


def plus_icon() -> QIcon:
    """Return the Omnia clipper app icon (the blue "+" mark)."""
    icon = QIcon()
    for size in (16, 32, 64, 128, 256, 512):
        icon.addPixmap(plus_pixmap(size))
    return icon


def search_pixmap(size: int = 128, color: str = "#ffffff") -> QPixmap:
    """Render a magnifier glyph at ``size`` px on a transparent background.

    Painted with the same proportions as :func:`plus_pixmap`'s stroke (11% of the side, round
    caps) so the two overlay buttons read as one set. Only the glyph is drawn — the caller
    supplies the button's circular fill.

    Args:
        size: Pixel size of the square pixmap.
        color: Stroke colour of the glyph.
    """
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = QPen(QColor(color))
    pen.setWidthF(size * 0.11)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    # Lens: a circle in the upper-left; handle: a short diagonal to the lower-right.
    radius = size * 0.26
    centre = QPointF(size * 0.44, size * 0.44)
    painter.drawEllipse(centre, radius, radius)
    start = QPointF(centre.x() + radius * 0.72, centre.y() + radius * 0.72)
    painter.drawLine(start, QPointF(size * 0.80, size * 0.80))
    painter.end()
    return pixmap


def search_icon(color: str = "#ffffff") -> QIcon:
    """Return the magnifier icon used by the lookup button."""
    icon = QIcon()
    for size in (16, 32, 64, 128):
        icon.addPixmap(search_pixmap(size, color))
    return icon


def wand_pixmap(size: int = 128, color: str = "#ffffff") -> QPixmap:
    """Render a wand-with-sparkles glyph at ``size`` px on a transparent background.

    A wand, not a tick. The button means "make this better"; a tick would read as "this is
    correct", which is the opposite of why anyone presses it.

    Same stroke proportions as :func:`plus_pixmap` and :func:`search_pixmap` (11% of the side,
    round caps) so all three overlay buttons read as one set. Only the glyph is drawn — the
    caller supplies the button's circular fill.

    Args:
        size: Pixel size of the square pixmap.
        color: Stroke colour of the glyph.
    """
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = QPen(QColor(color))
    pen.setWidthF(size * 0.11)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    # The wand: one diagonal from the lower-left to just past the middle.
    painter.drawLine(
        QPointF(size * 0.16, size * 0.84), QPointF(size * 0.60, size * 0.40)
    )
    # The sparkle at its tip: a four-pointed star, drawn as two short crossed strokes. Thinner
    # than the wand so the tip reads as a glint rather than as a second handle.
    sparkle = QPen(QColor(color))
    sparkle.setWidthF(size * 0.085)
    sparkle.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(sparkle)
    tip_x, tip_y, arm = size * 0.72, size * 0.28, size * 0.15
    painter.drawLine(QPointF(tip_x, tip_y - arm), QPointF(tip_x, tip_y + arm))
    painter.drawLine(QPointF(tip_x - arm, tip_y), QPointF(tip_x + arm, tip_y))
    painter.end()
    return pixmap


def wand_icon(color: str = "#ffffff") -> QIcon:
    """Return the wand icon used by the phrase-check button."""
    icon = QIcon()
    for size in (16, 32, 64, 128):
        icon.addPixmap(wand_pixmap(size, color))
    return icon


#: The translate glyph on a unit square: the strokes of a "文"-like mark, upper-left, and of a
#: letter "A", lower-right.
_TRANSLATE_STROKES = (
    ((0.30, 0.08), (0.30, 0.20)),  # the dot over the bar
    ((0.08, 0.22), (0.54, 0.22)),  # the bar
    ((0.44, 0.22), (0.36, 0.42), (0.10, 0.62)),  # one leg, to the lower-left
    ((0.18, 0.24), (0.26, 0.42), (0.42, 0.56)),  # the other, to the lower-right
    ((0.48, 0.92), (0.70, 0.40), (0.92, 0.92)),  # the two sides of the A
    ((0.56, 0.75), (0.84, 0.75)),  # its crossbar
)


def translate_pixmap(size: int = 128, color: str = "#ffffff") -> QPixmap:
    """Render the translate glyph (a "文"-like mark and an "A") on a transparent background.

    Thinner than the other glyphs (9% of the side): it has twice the strokes in the same space.
    Drawn rather than written, so it does not depend on the fonts installed.

    Args:
        size: Pixel size of the square pixmap.
        color: Stroke colour of the glyph.
    """
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = QPen(QColor(color))
    pen.setWidthF(size * 0.09)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for start, *rest in _TRANSLATE_STROKES:
        path = QPainterPath(QPointF(start[0] * size, start[1] * size))
        for x, y in rest:
            path.lineTo(x * size, y * size)
        painter.drawPath(path)
    painter.end()
    return pixmap


def translate_icon(color: str = "#ffffff") -> QIcon:
    """Return the icon used by the translate button."""
    icon = QIcon()
    for size in (16, 32, 64, 128):
        icon.addPixmap(translate_pixmap(size, color))
    return icon
