"""Turning what the user selected into a word and its context.

:class:`SelectionCapture` is the seam the app depends on; :mod:`.clipboard` is the backend
behind it (synthesised copy), :mod:`.ocr` reads text off the screen where nothing can be
selected, :mod:`.context` finds the sentence around the selection, and :mod:`.pdf` reads that
sentence out of the document when a PDF viewer exposes none.
"""

from __future__ import annotations

from .selection_capture import SelectionCapture

__all__ = ["SelectionCapture"]
