"""macOS context: the sentence around the selection, via the Accessibility (AX) layer.

The web clipper reads the DOM to grab the sentence around a word so the generated card has
accurate wording. The desktop equivalent uses the OS accessibility (AX) layer.

Why this is more than "read the focused element's value"
-------------------------------------------------------
Measured on macOS 15 (see the table below), the focused element alone only carries the text in
*native* text views. The apps people actually read in expose it elsewhere:

===============  ==================  ======================  ==============================
App              focused AXRole      focused ``AXValue``     where the text really is
===============  ==================  ======================  ==============================
TextEdit         ``AXTextArea``      the full text           the focused element itself
Chrome/Safari    ``AXWebArea``       **empty**               a descendant ``AXStaticText``
VSCode/Electron  ``AXTextArea``      the current line        the focused element — but ONLY
                                                             after AX is switched on (below)
===============  ==================  ======================  ==============================

So this backend does two things beyond reading one attribute:

1. **Wake the app's AX tree** (:func:`.accessibility_warmer.warm_accessibility`). Chromium builds its accessibility
   tree lazily — a cold Chrome answers ``AXFocusedUIElement`` with an error and only becomes
   readable ~2s after something asks. Electron apps (VSCode, Slack, …) stay dark until a client
   sets ``AXManualAccessibility``. Both are exactly what an assistive app does; warming is done
   per-pid, off the capture path, so by the time a gesture happens the tree is ready.
2. **Search the AX subtree** (:func:`..text_search.find_text_containing`) for the node whose value CONTAINS the
   selection, instead of trusting the focused node. Breadth-first from the focused element, then
   outward through a few ancestors, then the focused window. Measured cost once warm: 1 node in
   TextEdit/VSCode, 3 nodes in Chrome — 0 ms, so it is safe on the capture path.

:func:`..sentence.sentence_around` then trims the found text down to the enclosing sentence.

Every step degrades to returning the selection unchanged (no permission, unsupported app, PDF
image, text not found), so context capture is always best-effort and never raises.
"""

from __future__ import annotations

from typing import Any, Optional

from ...pdf import (
    PdfTextReader,
    is_pdf,
    parse_page_number,
    path_from_document_url,
    unique_occurrence,
)
from ..context_provider import AX_TIMEOUT_SECONDS, ContextProvider
from ..sentence import sentence_around
from ..text_search import MAX_ANCESTOR_HOPS, find_text_containing


class MacAXContextProvider(ContextProvider):
    """macOS Accessibility backend: the enclosing sentence of the selection.

    Finds the AX node that actually contains the selection (see the module docstring for why the
    focused element is not enough), then trims it to the enclosing sentence. Any failure —
    permission not granted, an app exposing no AX text, a PDF image, the selection not found —
    degrades to returning the selection unchanged.
    """

    def __init__(self) -> None:
        # Caches the opened PDF between captures; re-opening a 90-page document each time would
        # be wasteful, and the reader keys on mtime so an edited file is still re-read.
        self._pdf_reader = PdfTextReader()

    def resolve(
        self, selection: str, position: Optional[tuple[int, int]] = None
    ) -> str:
        selection = selection.strip()
        if not selection:
            return selection
        # The POINT the user gestured at is the strongest signal there is: the accessibility
        # element under it is the paragraph they were actually reading, so the right occurrence
        # of a repeated word is identified rather than guessed. Tried first for that reason.
        if position is not None:
            located = self._context_at_position(selection, position)
            if located:
                return located
        try:
            text = self._surrounding_text(selection)
        except Exception:  # pragma: no cover - needs a live macOS AX session
            return selection
        if not text:
            # Accessibility gave nothing. In a PDF that is not a bug to work around but a hard
            # wall (Preview exposes only AXSelectedText), so read the document itself instead.
            return self._pdf_context(selection) or selection
        index = text.find(selection)
        if index < 0:
            return selection
        return sentence_around(text, index, len(selection)) or selection

    def _context_at_position(
        self, selection: str, position: tuple[int, int]
    ) -> str:  # pragma: no cover - macOS + a live AX session only
        """Return the sentence around ``selection`` in the element under ``position``, or ``""``.

        ``AXUIElementCopyElementAtPosition`` resolves to the smallest element at a screen point.
        Measured in Preview, scanning down a page returns five DIFFERENT paragraphs (33 to 367
        characters each), so this really does localise — which is what makes a repeated word
        resolvable: we read the paragraph the reader clicked in, not the first one on the page.

        Walks up through ancestors when the exact hit carries no text (a point can land on a
        wrapper), stopping as soon as an ancestor holds the selection.
        """
        try:
            from ApplicationServices import (
                AXUIElementCopyAttributeValue,
                AXUIElementCopyElementAtPosition,
                AXUIElementCreateSystemWide,
                AXUIElementSetMessagingTimeout,
            )

            system = AXUIElementCreateSystemWide()
            AXUIElementSetMessagingTimeout(system, AX_TIMEOUT_SECONDS)
            err, element = AXUIElementCopyElementAtPosition(
                system, float(position[0]), float(position[1]), None
            )
            if err != 0 or element is None:
                return ""

            def attribute(node: Any, name: str) -> Any:
                code, value = AXUIElementCopyAttributeValue(node, name, None)
                return value if code == 0 else None

            def value_of(node: Any) -> Optional[str]:
                value = attribute(node, "AXValue")
                return value if isinstance(value, str) else None

            def children_of(node: Any) -> list:
                return list(attribute(node, "AXChildren") or [])

            # A point often lands on a WRAPPER that holds no text of its own, so searching only
            # the hit and its ancestors left gaps. Reuse the same breadth-first search the
            # focused-element route uses: it descends into children too, and returns the
            # tightest node containing the selection.
            roots: list[Any] = []
            node = element
            for _ in range(MAX_ANCESTOR_HOPS + 1):
                if node is None:
                    break
                roots.append(node)
                node = attribute(node, "AXParent")
            text = find_text_containing(roots, selection, value_of, children_of)
            if not text:
                return ""
            index = text.find(selection)
            return sentence_around(text, index, len(selection)) if index >= 0 else ""
        except Exception:
            return ""

    def _pdf_context(
        self, selection: str
    ) -> str:  # pragma: no cover - macOS + a PDF viewer only
        """Return the enclosing sentence read from the open PDF, or ``""``.

        Uses the focused window's ``AXDocument`` (which file) and title (which page), then reads
        the page with PDFKit. Best-effort at every step: any failure just means no context.
        """
        try:
            from AppKit import NSWorkspace
            from ApplicationServices import (
                AXUIElementCopyAttributeValue,
                AXUIElementCreateApplication,
                AXUIElementSetMessagingTimeout,
            )

            app = NSWorkspace.sharedWorkspace().frontmostApplication()
            if app is None:
                return ""
            ax_app = AXUIElementCreateApplication(app.processIdentifier())
            AXUIElementSetMessagingTimeout(ax_app, AX_TIMEOUT_SECONDS)

            def attribute(element: Any, name: str) -> Any:
                err, value = AXUIElementCopyAttributeValue(element, name, None)
                return value if err == 0 else None

            window = attribute(ax_app, "AXFocusedWindow")
            if window is None:
                return ""
            path = path_from_document_url(str(attribute(window, "AXDocument") or ""))
            if not path or not is_pdf(path):
                return ""
            page = parse_page_number(str(attribute(window, "AXTitle") or ""))
            texts = self._pdf_reader.page_texts(path, page)
            if not texts:
                return ""
            # With a known page there is exactly one text (that page). Without one, every page is
            # joined so uniqueness is judged across the WHOLE document — either way the word must
            # be unambiguous before its sentence is used (see unique_occurrence).
            haystack = texts[0] if page is not None else "\n\n".join(texts)
            index = unique_occurrence(haystack, selection)
            if index < 0:
                return ""
            return sentence_around(haystack, index, len(selection))
        except Exception:
            return ""

    @staticmethod
    def _surrounding_text(
        selection: str,
    ) -> str:  # pragma: no cover - macOS + Accessibility permission only
        """Return the text of the AX node containing ``selection`` (or ``""``)."""
        from AppKit import NSWorkspace
        from ApplicationServices import (
            AXUIElementCopyAttributeValue,
            AXUIElementCreateApplication,
            AXUIElementSetMessagingTimeout,
        )

        app = NSWorkspace.sharedWorkspace().frontmostApplication()
        if app is None:
            return ""
        ax_app = AXUIElementCreateApplication(app.processIdentifier())
        AXUIElementSetMessagingTimeout(ax_app, AX_TIMEOUT_SECONDS)

        def attribute(element: Any, name: str) -> Any:
            err, value = AXUIElementCopyAttributeValue(element, name, None)
            return value if err == 0 else None

        def value_of(element: Any) -> Optional[str]:
            value = attribute(element, "AXValue")
            return value if isinstance(value, str) else None

        def children_of(element: Any) -> list:
            return list(attribute(element, "AXChildren") or [])

        focused = attribute(ax_app, "AXFocusedUIElement")
        # Roots, most-likely first: the focused element, a few ancestors (the text may live in a
        # sibling subtree), then the focused window as a last resort.
        roots: list[Any] = []
        node = focused
        for _ in range(MAX_ANCESTOR_HOPS + 1):
            if node is None:
                break
            roots.append(node)
            node = attribute(node, "AXParent")
        roots.append(attribute(ax_app, "AXFocusedWindow"))
        return find_text_containing(roots, selection, value_of, children_of)
