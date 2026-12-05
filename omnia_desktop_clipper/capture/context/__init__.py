"""Context capture: the sentence around a selection, so the card carries real wording.

:class:`ContextProvider` is the seam (one backend per platform, chosen by
:meth:`ContextProvider.for_platform`); :func:`find_text_containing` is the bounded search both
accessibility backends share, and :func:`sentence_around` trims what they find to the sentence.
"""

from __future__ import annotations

from .context_provider import (
    AX_TIMEOUT_SECONDS,
    ContextProvider,
    SelectionContextProvider,
)
from .sentence import sentence_around
from .text_search import find_text_containing

__all__ = [
    "AX_TIMEOUT_SECONDS",
    "ContextProvider",
    "SelectionContextProvider",
    "find_text_containing",
    "sentence_around",
]
