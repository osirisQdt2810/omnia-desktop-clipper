"""Open a PDF and read a page's text, with whichever library this platform has.

PDFKit ships with macOS; everywhere else pypdf (pure Python) does the job. The rest of the PDF
route — which page to search, whether the word is unambiguous there, where the sentence ends —
does not care which, and talks only to :class:`PdfEngine`.
"""

from __future__ import annotations

import abc
import sys
from typing import Any, Optional


class PdfEngine(abc.ABC):
    """Opens a PDF and reads a page's text. One implementation per platform's available library.

    This seam exists because PDFKit is macOS-only, and the rest of this module -- which page to
    search, whether the word is unambiguous there, where the sentence ends -- is not. Splitting
    the engine out is what lets Windows reuse all of that instead of reimplementing it.
    """

    @classmethod
    def for_platform(cls, platform_name: Optional[str] = None) -> PdfEngine:
        """Return the PDF engine for this platform."""
        platform_name = sys.platform if platform_name is None else platform_name
        return PdfKitEngine() if platform_name == "darwin" else PyPdfEngine()

    @abc.abstractmethod
    def open(self, path: str) -> Any:
        """Return an opened document handle for ``path``, or ``None`` when it cannot be read."""

    @abc.abstractmethod
    def page_count(self, document: Any) -> int:
        """Return the number of pages in ``document`` (0 when it cannot be told)."""

    @abc.abstractmethod
    def page_text(self, document: Any, index: int) -> str:
        """Return page ``index``'s text (``""`` when it has none or cannot be read)."""


class PdfKitEngine(PdfEngine):
    """macOS: PDFKit, which ships with the OS and needs no dependency."""

    def open(self, path: str) -> Any:  # pragma: no cover - needs PDFKit (macOS)
        try:
            from Foundation import NSURL
            from Quartz import PDFDocument

            return PDFDocument.alloc().initWithURL_(NSURL.fileURLWithPath_(path))
        except Exception:
            return None

    def page_count(self, document: Any) -> int:  # pragma: no cover - needs PDFKit
        try:
            return int(document.pageCount())
        except Exception:
            return 0

    def page_text(self, document: Any, index: int) -> str:  # pragma: no cover - PDFKit
        try:
            page = document.pageAtIndex_(index)
            return str(page.string() or "") if page is not None else ""
        except Exception:
            return ""


class PyPdfEngine(PdfEngine):
    """Everywhere else: pypdf, pure Python and cross-platform.

    Text extraction is not as good as PDFKit's on complex layouts, which is the honest cost of
    reading a PDF without an OS library. It is enough for the job here: find one word and the
    sentence around it.
    """

    def open(self, path: str) -> Any:
        try:
            from pypdf import PdfReader

            return PdfReader(path)
        except Exception:
            return None

    def page_count(self, document: Any) -> int:
        try:
            return len(document.pages)
        except Exception:
            return 0

    def page_text(self, document: Any, index: int) -> str:
        try:
            return str(document.pages[index].extract_text() or "")
        except Exception:
            return ""
