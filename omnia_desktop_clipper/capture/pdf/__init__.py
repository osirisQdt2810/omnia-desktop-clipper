"""Read the sentence around a selection out of the PDF itself, where accessibility cannot.

A PDF viewer exposes no text around a selection on either platform, so the context route reads
the document instead: :mod:`.pdf_location` turns what the viewer says (a document URL, a page
reading) into a path and a page, :mod:`.windows_pdf` finds the file on Windows where no viewer
says it, :class:`PdfEngine` opens it with this platform's library, and :class:`PdfTextReader`
returns the page text, cached by file and modification time. :func:`unique_occurrence` is the
honesty gate: a word that repeats on the page is not guessed at.
"""

from __future__ import annotations

from .pdf_engine import PdfEngine, PdfKitEngine, PyPdfEngine
from .pdf_location import (
    is_pdf,
    parse_page_number,
    parse_page_position,
    path_from_document_url,
)
from .pdf_text_reader import PdfTextReader, pages_to_search, unique_occurrence
from .windows_pdf import open_pdf_for, pdf_name_from_title

__all__ = [
    "PdfEngine",
    "PdfKitEngine",
    "PdfTextReader",
    "PyPdfEngine",
    "is_pdf",
    "open_pdf_for",
    "pages_to_search",
    "parse_page_number",
    "parse_page_position",
    "path_from_document_url",
    "pdf_name_from_title",
    "unique_occurrence",
]
