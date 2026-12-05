"""Check a selected phrase for mistakes, and keep a correction as a note.

:class:`CheckClient` is the transport (``/check`` and ``/check/save``); :class:`Correction` is
omnia's answer — a list of fixes, each with its reason, and the rewrite; :class:`CorrectionState`
is what the correction panel is showing, with the staleness rule (only the latest request's
answer lands), held with no Qt in it.
"""

from __future__ import annotations

from .check_client import (
    CheckClient,
    CheckError,
    SaveResult,
    error_message,
    to_save_result,
)
from .correction import (
    DEFAULT_FIXES_SHOWN,
    MODES,
    SPOKEN,
    WRITTEN,
    Correction,
    Fix,
    to_correction,
)
from .correction_state import (
    MODE_LABELS,
    MODE_TOOLTIPS,
    CorrectionState,
    mode_label,
    rich_rewrite,
)

__all__ = [
    "DEFAULT_FIXES_SHOWN",
    "MODES",
    "MODE_LABELS",
    "MODE_TOOLTIPS",
    "SPOKEN",
    "WRITTEN",
    "CheckClient",
    "CheckError",
    "Correction",
    "CorrectionState",
    "Fix",
    "SaveResult",
    "error_message",
    "mode_label",
    "rich_rewrite",
    "to_correction",
    "to_save_result",
]
