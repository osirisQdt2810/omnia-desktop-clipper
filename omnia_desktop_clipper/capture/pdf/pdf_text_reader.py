"""Read the sentence around a selection out of the PDF itself, when accessibility cannot.

Preview.app is a wall for the normal route: measured on macOS 15, its focused element exposes
``AXSelectedText`` and **nothing else** — no ``AXValue``, no ``AXSelectedTextRange``, no
``AXStringForRange``, no text markers. There is simply no accessibility API that returns the
text *around* a PDF selection, so the generic provider can only ever hand back the selected word.

But Preview does tell us which file is open (the focused window's ``AXDocument``) and which page
is showing (its title), and macOS ships PDFKit. So for a PDF we skip accessibility and read the
document: open it, take the current page's text, and cut the sentence out of that.

Restricting to the current page is the part that matters. A word like "inference" occurs 154
times in a real dissertation, and a whole-document search happily returns the title page — a
plausible-looking sentence the reader never saw. Page-scoped, the same lookup returns the
sentence actually on screen, in about 4 ms.
"""

from __future__ import annotations

import os
from typing import Any, Optional

from .pdf_engine import PdfEngine

# Only the page on screen is searched. Looking at neighbours as well sounded harmless — a
# sentence can straddle a page break — but combined with the uniqueness gate it silently jumped
# to a DIFFERENT page whenever the word repeated on the current one, handing back a sentence the
# reader was not looking at. That is precisely the guess this module refuses to make.


def pages_to_search(page_number: Optional[int], page_count: int) -> list[int]:
    """Return the 0-based page indices to search.

    A known page number gives exactly that page — the one the reader is looking at. Without one
    every page is searched, which is still guess-free because the caller then requires the word
    to be unique across the WHOLE document: unique everywhere means it can only be the one that
    was selected.

    Args:
        page_number: The 1-based page on screen, or ``None`` if it could not be parsed.
        page_count: How many pages the document has.
    """
    if page_count <= 0:
        return []
    if page_number is None:
        return list(range(page_count))
    current = page_number - 1
    return [current] if 0 <= current < page_count else []


def unique_occurrence(text: str, needle: str) -> int:
    """Index of ``needle`` in ``text`` when it appears EXACTLY once, else ``-1``.

    This is the honesty gate for the PDF route. A page holds ~3000 characters and accessibility
    cannot say WHICH occurrence the reader highlighted — Preview exposes the whole page as one
    static-text block, and there is no selection range or text marker to locate within it. So a
    repeated word leaves us guessing, and a confidently-wrong sentence the reader never looked at
    is worse than no context at all: it would be copied into a card as if it were the source.

    One occurrence means no guess is involved, which is the only case we act on.

    Args:
        text: The page text to search.
        needle: The captured selection.
    """
    if not text or not needle:
        return -1
    lowered, target = text.lower(), needle.lower()
    first = lowered.find(target)
    if first < 0 or lowered.find(target, first + 1) >= 0:
        return -1
    return first


class PdfTextReader:
    """Opens PDFs through a :class:`PdfEngine` and caches them by path + modification time.

    Re-opening a 90-page document on every capture would be wasteful; keying the cache on the
    file's mtime means an edited document is still re-read.
    """

    def __init__(self, engine: Optional[PdfEngine] = None) -> None:
        self._engine = engine if engine is not None else PdfEngine.for_platform()
        self._path: str = ""
        self._stamp: float = -1.0
        self._document: Any = None

    def document(self, path: str) -> Any:
        """Return the opened document for ``path``, or ``None`` if it cannot be read."""
        try:
            stamp = os.path.getmtime(path)
        except OSError:
            return None
        if self._path == path and self._stamp == stamp:
            # Hits for a FAILURE too. A damaged PDF -- a partial download, or a scanner-made
            # file with a broken startxref -- sends pypdf into rebuilding the xref table, which
            # reads the whole file in Python looking for object markers: seconds of CPU on a
            # large scan, on the Qt main thread. Caching only successes meant paying that on
            # every capture for as long as the document stayed open.
            return self._document
        document = self._engine.open(path)
        self._path, self._stamp, self._document = path, stamp, document
        return document

    def page_count(self, path: str) -> int:
        """How many pages ``path`` has, or 0.

        Public because a page reading taken from a viewer's toolbar has to be CHECKED against
        it -- a find bar and a page box are indistinguishable by shape alone.
        """
        document = self.document(path)
        return self._engine.page_count(document) if document is not None else 0

    def page_texts(self, path: str, page_number: Optional[int]) -> list[str]:
        """Return the text of the pages worth searching, nearest the reader first."""
        document = self.document(path)
        if document is None:
            return []
        count = self._engine.page_count(document)
        if count <= 0:
            return []
        return [
            self._engine.page_text(document, index)
            for index in pages_to_search(page_number, count)
        ]
