"""What omnia answers when asked to translate a selection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Translation:
    """One translated selection. Every text is plain: nothing in it is markup."""

    #: The translation, line breaks included.
    text: str
    #: The language the selection was in, or ``""`` when omnia does not know.
    source: str = ""


def to_translation(payload: dict[str, Any]) -> Translation:
    """Convert the service payload into a :class:`Translation`, tolerating missing keys."""
    return Translation(
        text=str(payload.get("translation") or "").strip(),
        source=str(payload.get("source") or "").strip(),
    )
