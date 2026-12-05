"""Trim a block of text down to the sentence around a selection — pure string scanning.

Every context route ends here: whatever text the accessibility layer, UI Automation or a PDF
page gave back, the card gets the enclosing sentence of the selection, not the whole block.
"""

from __future__ import annotations

# Characters that end a sentence. A newline is deliberately NOT one: a sentence in a document,
# an editor or a wrapped web page routinely spans lines, and stopping at the line break was
# giving "context = this line" instead of the actual sentence.
_SENTENCE_ENDERS = ".!?"
# Hard boundaries that always stop the scan: a blank line separates paragraphs, so the sentence
# can never run past one even when nobody wrote a full stop.
_PARAGRAPH_BREAK = "\n\n"
# Cap on how far the scan may run without meeting a sentence ender (code, lists, headings often
# have none). Beyond this we fall back to the selection's own line, which is always sane.
_MAX_SENTENCE_CHARS = 400


def sentence_around(text: str, start: int, length: int) -> str:
    """Return the sentence in ``text`` that contains the span ``[start, start+length)``.

    Scans outward to the nearest sentence ender (``.``/``!``/``?``), **crossing line breaks** —
    a sentence in prose, an editor or a wrapped page regularly spans lines, and treating a
    newline as an ender was what made the captured context read as "just this line".

    Two guards keep that from over-reaching:

    * a blank line (paragraph break) always stops the scan;
    * if no ender is met within :data:`_MAX_SENTENCE_CHARS`, the span falls back to the
      selection's own line — text without full stops (code, lists, headings) must not return a
      whole document.

    Returns ``""`` for an out-of-range span.

    Args:
        text: The full surrounding text (e.g. the focused field's value).
        start: The span's start index within ``text``.
        length: The span's length.

    Returns:
        The enclosing sentence with internal line breaks collapsed to spaces, or ``""``.
    """
    if start < 0 or length < 0 or start + length > len(text):
        return ""
    end = start + length
    left = _scan_left(text, start)
    right = _scan_right(text, end)
    if right - left > _MAX_SENTENCE_CHARS:
        left, right = _line_bounds(text, start, end)
    return " ".join(text[left:right].split())


def _scan_left(text: str, start: int) -> int:
    """Index just after the sentence ender / paragraph break preceding ``start``."""
    limit = max(0, start - _MAX_SENTENCE_CHARS)
    index = start
    while index > limit:
        if text[index - 1] in _SENTENCE_ENDERS:
            return index
        if (
            text[index - 1] == "\n"
            and text[max(0, index - 2) : index] == _PARAGRAPH_BREAK
        ):
            return index
        index -= 1
    return index


def _scan_right(text: str, end: int) -> int:
    """Index just after the sentence ender / before the paragraph break following ``end``."""
    limit = min(len(text), end + _MAX_SENTENCE_CHARS)
    index = end
    while index < limit:
        if text[index] in _SENTENCE_ENDERS:
            return index + 1  # keep the full stop as part of the sentence
        if text[index : index + 2] == _PARAGRAPH_BREAK:
            return index
        index += 1
    return index


def _line_bounds(text: str, start: int, end: int) -> tuple[int, int]:
    """The bounds of the line(s) holding ``[start, end)`` — the no-full-stop fallback."""
    left = text.rfind("\n", 0, start) + 1
    right = text.find("\n", end)
    return left, len(text) if right < 0 else right
