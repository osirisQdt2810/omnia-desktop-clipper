"""Colour tokens + stylesheet for the lookup UI, in light and dark macOS appearance.

Kept as plain data (a :class:`Palette` of tokens) plus one :func:`stylesheet` builder, so the
widgets never hardcode a colour and the whole look changes from one place. The appearance is
detected from Qt's own palette rather than a macOS API, which keeps this file import-safe and
testable, and automatically follows the system setting Qt already resolved.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

# The brand blue shared with the "+" overlay and the web clipper.
ACCENT = "#2f81f7"


@dataclass(frozen=True)
class Palette:
    """The colour tokens the lookup UI paints with."""

    bg: str
    surface: str
    border: str
    text: str
    muted: str
    accent: str
    chip_bg: str
    shadow: str
    # The surface colour as a plain hex, so translucent variants can be mixed from it.
    surface_rgb: str
    # Same for the muted colour (field captions soften it further).
    muted_rgb: str
    # The translation panel's accent (indigo, the colour of its button on the pill).
    translate: str


LIGHT = Palette(
    bg="#ffffff",
    surface="#f6f7f9",
    border="#dfe3e8",
    text="#16191d",
    muted="#6b727c",
    accent=ACCENT,
    chip_bg="#eef2f7",
    shadow="rgba(0, 0, 0, 60)",
    surface_rgb="#f6f7f9",
    muted_rgb="#6b727c",
    translate="#5b5bd6",
)

DARK = Palette(
    bg="#1e2127",
    surface="#262a31",
    border="#363b44",
    text="#e8eaed",
    muted="#9aa1ac",
    accent="#5aa0ff",
    chip_bg="#2e333c",
    shadow="rgba(0, 0, 0, 140)",
    surface_rgb="#262a31",
    muted_rgb="#9aa1ac",
    translate="#8080f0",
)

# Card-state accent colours (new / learning / review / relearning), used for the state pill.
STATE_COLORS = {
    "new": "#3b82f6",
    "learning": "#f59e0b",
    "relearning": "#ef4444",
    "review": "#22a06b",
}


def is_dark(app: Optional[Any] = None) -> bool:
    """Whether the app is currently rendering in a dark appearance.

    Derived from Qt's resolved window colour (lightness < 50%) rather than a platform API, so it
    works on every OS and needs no pyobjc.

    Args:
        app: A ``QApplication`` (defaults to the running instance). ``None``/no instance -> light.
    """
    try:
        from PyQt6.QtWidgets import QApplication

        instance = app or QApplication.instance()
        if instance is None:
            return False
        return instance.palette().window().color().lightness() < 128
    except Exception:
        return False


def palette(app: Optional[Any] = None) -> Palette:
    """Return the palette matching the current appearance."""
    return DARK if is_dark(app) else LIGHT


def state_color(state: str) -> str:
    """The accent colour for a card state name (unknown states fall back to review green)."""
    return STATE_COLORS.get(state, STATE_COLORS["review"])


def rgba(hex_color: str, alpha: float) -> str:
    """Public alias of :func:`_rgba`, for widgets that build a gradient inline."""
    return _rgba(hex_color, alpha)


def _rgba(hex_color: str, alpha: float) -> str:
    """``#rrggbb`` -> ``rgba(r, g, b, a)`` for translucent QSS fills."""
    value = hex_color.lstrip("#")
    r, g, b = (int(value[i : i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r}, {g}, {b}, {alpha:.2f})"


#: The correction panel's accent, in one place so the panel, its icon and its marked words
#: cannot drift apart. Not on :class:`Palette`: it is the same green in light and dark, because
#: it is carrying a MEANING ("this is the corrected half") rather than following the appearance.
_CORRECTION_ACCENT = "#1f9d63"
#: What was written, on its way out. Red enough to read as "this was wrong" without shouting.
_CORRECTION_BEFORE = "#c0554c"
#: A save that did not happen, reported BESIDE a correction that is still good. Amber rather
#: than the red above: that red says "this text was wrong", and the text is not the problem —
#: one press did not work and can be repeated.
_SAVE_FAILED = "#b06f16"


def correction_accent() -> str:
    """The correction panel's accent colour, for the parts painted rather than styled."""
    return _CORRECTION_ACCENT


def _answer_panel_rules(prefix: str, accent: str, colors: Palette) -> str:
    """The header band and the buttons of one answer panel, in its accent.

    The correction and the translation panel are the same window in different colours, so their
    names differ only by ``prefix`` (``#correctBand``, ``#translateBand``, …).
    """
    return f"""
    #{prefix}Band {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
            stop:0 {_rgba(accent, 0.10)}, stop:1 rgba(0, 0, 0, 0));
        border: 1px solid {_rgba(accent, 0.26)};
        border-radius: 10px;
    }}
    QPushButton#{prefix}Action {{
        background: transparent;
        color: {colors.muted};
        border: 1px solid {colors.border};
        border-radius: 7px;
        padding: 3px 10px;
        font-size: 11px;
    }}
    QPushButton#{prefix}Action:hover {{ color: {accent}; border-color: {accent}; }}
    QPushButton#{prefix}Active {{
        background: {accent};
        color: white;
        border: 1px solid {accent};
        border-radius: 7px;
        padding: 3px 10px;
        font-size: 11px;
        font-weight: 600;
    }}
    """


def stylesheet(colors: Palette) -> str:
    """Build the lookup panel's QSS from ``colors``.

    One sheet for the whole panel: object names (``#lookupRoot``, ``#lookupTitle``, …) keep the
    widget code free of inline styling.

    The three bands are styled to look DIFFERENT on purpose. They previously shared the same
    pill-row shape, so the panel read as two identical stripes and the eye had no hierarchy:

    * the header is a soft gradient wash carrying the word and its state;
    * the switcher is a segmented control — connected, filled-when-active;
    * each field is a translucent card with a thin accent spine, lifting on hover.
    """
    accent_soft = _rgba(colors.accent, 0.10)
    accent_edge = _rgba(colors.accent, 0.22)
    field_bg = _rgba(colors.surface_rgb, 0.55)
    field_bg_hover = _rgba(colors.surface_rgb, 0.95)
    # The correction panel's own accent. GREEN against the lookup panel's blue, deliberately:
    # the two open from the same pill over the same selection and answer different questions,
    # so a glance has to be enough to tell which one is on screen.
    correct = _CORRECTION_ACCENT
    correct_soft = "rgba(31, 157, 99, 0.10)"
    correct_edge = "rgba(31, 157, 99, 0.26)"
    return f"""
    {_answer_panel_rules("correct", correct, colors)}
    #fixCard {{
        background: {field_bg};
        border: 1px solid {colors.border};
        border-left: 3px solid {correct_edge};
        border-radius: 8px;
    }}
    #fixCard:hover {{
        background: {field_bg_hover};
        border-left: 3px solid {correct};
    }}
    #fixBefore {{ font-size: 13px; color: {_CORRECTION_BEFORE}; }}
    #fixAfter {{ font-size: 13px; color: {correct}; font-weight: 600; }}
    #fixArrow {{ font-size: 11px; color: {colors.muted}; }}
    #fixKind {{
        font-size: 10px; color: {colors.muted};
        text-transform: uppercase; letter-spacing: 0.4px;
    }}
    #fixWhy {{ font-size: 12px; color: {colors.text}; }}
    #correctedText {{ font-size: 14px; color: {colors.text}; }}
    #correctGood {{
        font-size: 13px; color: {correct};
        background: {correct_soft}; border-radius: 8px; padding: 9px 11px;
    }}
    #correctWarn {{
        font-size: 13px; color: {_SAVE_FAILED};
        background: rgba(176, 111, 22, 0.10); border-radius: 8px; padding: 9px 11px;
    }}
    {_answer_panel_rules("translate", colors.translate, colors)}
    #translationText {{ background: transparent; color: {colors.text}; }}
    #languageMenu {{
        background: {colors.bg}; color: {colors.text};
        border: 1px solid {colors.border}; padding: 4px;
    }}
    #languageMenu::item {{ padding: 4px 22px 4px 8px; border-radius: 4px; }}
    #languageMenu::item:selected {{ background: {colors.translate}; color: white; }}
    #headerBand {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
            stop:0 {accent_soft}, stop:1 rgba(0, 0, 0, 0));
        border: 1px solid {accent_edge};
        border-radius: 10px;
    }}
    #fieldCard {{
        background: {field_bg};
        border: 1px solid {colors.border};
        border-left: 3px solid {accent_edge};
        border-radius: 8px;
    }}
    #fieldCard:hover {{
        background: {field_bg_hover};
        border-left: 3px solid {colors.accent};
    }}
    #segment {{
        background: transparent;
        color: {colors.muted};
        border: 1px solid {colors.border};
        border-radius: 8px;
        padding: 4px 12px;
        font-size: 12px;
    }}
    #segment:hover {{ color: {colors.text}; border-color: {colors.accent}; }}
    #segmentActive {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 {colors.accent}, stop:1 {_rgba(colors.accent, 0.82)});
        color: white;
        border: 1px solid {colors.accent};
        border-radius: 8px;
        padding: 4px 12px;
        font-size: 12px;
        font-weight: 600;
    }}
    #metaLine {{ font-size: 11px; color: {colors.muted}; }}
    #lookupRoot {{
        background: {colors.bg};
        border: 1px solid {colors.border};
        border-radius: 12px;
    }}
    QLabel {{ color: {colors.text}; }}
    #lookupTitle {{
        font-size: 20px;
        font-weight: 600;
        color: {colors.text};
    }}
    #lookupSubtitle, #fieldName, #lookupHint {{
        font-size: 11px;
        color: {colors.muted};
    }}
    #fieldName {{
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.4px;
    }}
    #fieldText {{ font-size: 13px; color: {colors.text}; }}
    #chip {{
        background: {colors.chip_bg};
        color: {colors.muted};
        border-radius: 9px;
        padding: 2px 8px;
        font-size: 11px;
    }}
    #separator {{ background: {colors.border}; }}
    QScrollArea {{ background: transparent; border: none; }}
    QScrollArea > QWidget > QWidget {{ background: transparent; }}
    QScrollBar:vertical {{
        background: transparent; width: 8px; margin: 4px 2px 4px 0;
    }}
    QScrollBar::handle:vertical {{
        background: {colors.border}; border-radius: 4px; min-height: 24px;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QPushButton#lookupAction {{
        background: {colors.surface};
        color: {colors.text};
        border: 1px solid {colors.border};
        border-radius: 7px;
        padding: 5px 12px;
        font-size: 12px;
    }}
    QPushButton#lookupAction:hover {{ border-color: {colors.accent}; color: {colors.accent}; }}
    QPushButton#lookupAction:disabled {{ color: {_rgba(colors.muted_rgb, 0.45)}; }}
    QPushButton#fieldGenerate {{
        background: transparent;
        color: {colors.muted};
        border: 1px solid {colors.border};
        border-radius: 6px;
        padding: 1px 6px;
        font-size: 12px;
    }}
    QPushButton#fieldGenerate:hover {{ color: {colors.accent}; border-color: {colors.accent}; }}
    QPushButton#fieldGenerate:disabled {{ color: {_rgba(colors.muted_rgb, 0.45)}; }}
    #fieldStatus {{ font-size: 11px; color: {colors.muted}; font-style: italic; }}
    QLineEdit#lookupSearch {{
        background: {colors.surface};
        color: {colors.text};
        border: 1px solid {colors.border};
        border-radius: 8px;
        padding: 6px 10px;
        font-size: 13px;
    }}
    QLineEdit#lookupSearch:focus {{ border-color: {colors.accent}; }}
    """
