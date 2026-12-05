"""Regenerate a note's fields through omnia's Smart Notes, from the lookup panel.

:class:`GenerateClient` is the mutating transport (``/generate``); :class:`GenerateOutcome` is
its field-by-field answer; :class:`RegenerationState` is what the panel knows about a
regeneration in progress — what may be pressed, what is running, why a field did not generate —
held with no Qt in it so those rules test headless.
"""

from __future__ import annotations

from .generate_client import GenerateClient, GenerateError, error_message
from .generate_outcome import (
    STATUS_GENERATED,
    FieldGeneration,
    GenerateOutcome,
    describe_status,
)
from .regeneration_state import (
    GENERATE_GLYPH,
    NO_ANSWER,
    REGEN_OFF_HINT,
    REGEN_UNAVAILABLE_HINT,
    REGENERATE_ALL,
    RUNNING,
    SPIN_FRAMES,
    ControlState,
    RegenerationState,
)

__all__ = [
    "GENERATE_GLYPH",
    "NO_ANSWER",
    "REGENERATE_ALL",
    "REGEN_OFF_HINT",
    "REGEN_UNAVAILABLE_HINT",
    "RUNNING",
    "SPIN_FRAMES",
    "STATUS_GENERATED",
    "ControlState",
    "FieldGeneration",
    "GenerateClient",
    "GenerateError",
    "GenerateOutcome",
    "RegenerationState",
    "describe_status",
    "error_message",
]
