"""Which PDF a viewer has open, and which page it is showing — read from what the viewer says.

macOS hands both over: the focused window's ``AXDocument`` is a ``file://`` URL and Preview puts
the page in the window title. Windows viewers show the page in their toolbar instead (see
:mod:`.windows_pdf` for where the file comes from there). Either way the reading is a string,
and turning it into a path and a page number is pure — so it lives here, tested on its own.
"""

from __future__ import annotations

import re
from typing import Optional
from urllib.parse import unquote, urlparse

# Preview titles a window "<file> — Page 57 of 90"; other viewers use "57 / 90". Both give the
# page the reader is on, which is the only reliable way to pick the right occurrence.
_PAGE_IN_TITLE_RE = re.compile(r"(\d+)\s*(?:of|/)\s*(\d+)")


def parse_page_position(text: str) -> Optional[tuple[int, int]]:
    """Return ``(page, total)`` from a "57 of 90" / "57 / 90" reading, or ``None``.

    The TOTAL is what makes the reading checkable. On Windows the page is taken from a control
    in the viewer's own toolbar, and a find bar reading ``"3 of 17"`` has exactly the same shape
    as a page box reading ``"40 / 90"``. Comparing the total against the document's real page
    count tells them apart; the page alone cannot.

    Args:
        text: A window title or a control's text.
    """
    match = _PAGE_IN_TITLE_RE.search(text or "")
    if not match:
        return None
    page, total = int(match.group(1)), int(match.group(2))
    if page <= 0 or total <= 0 or page > total:
        return None
    return page, total


def parse_page_number(title: str) -> Optional[int]:
    """Return the 1-based page number from a PDF window title, or ``None``.

    Args:
        title: The window title, e.g. ``"report.pdf - Page 57 of 90"``.
    """
    position = parse_page_position(title)
    return position[0] if position else None


def path_from_document_url(document_url: str) -> str:
    """Return a local filesystem path from an ``AXDocument`` URL, or ``""``.

    Only local ``file://`` documents are usable — a remote one is not ours to fetch.
    """
    url = (document_url or "").strip()
    if not url:
        return ""
    parsed = urlparse(url)
    if parsed.scheme and parsed.scheme != "file":
        return ""
    return unquote(parsed.path) if parsed.scheme == "file" else url


def is_pdf(path: str) -> bool:
    """Whether ``path`` names a PDF (the only document type this module can read)."""
    return path.lower().endswith(".pdf")
