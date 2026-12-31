"""What the translation panel is showing, with no Qt in it.

The ticket rule is :class:`~omnia_desktop_clipper.lookup.panel_request.PanelRequest`'s; what is
added here is the language asked for and the answer.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from ..panel_request import PanelRequest
from .languages import DEFAULT_TARGET
from .translation import Translation


@dataclass
class TranslationState(PanelRequest):
    """Everything the translation panel needs to draw itself."""

    #: The language the panel translates into. For this panel only: the setting is not changed.
    target: str = DEFAULT_TARGET
    #: The answer, once there is one.
    translation: Optional[Translation] = None

    @property
    def source(self) -> str:
        """The language the selection was in, or ``""`` while it is not known."""
        return self.translation.source if self.translation is not None else ""

    def start(self, phrase: str, target: str) -> int:
        """Begin a new request and return its ticket."""
        self.target = target or DEFAULT_TARGET
        self.translation = None
        return self.begin(phrase)

    def accept(self, ticket: int, translation: Translation) -> bool:
        """Take an answer if it is still the one being waited for. Returns whether it landed."""
        if not self.is_wanted(ticket):
            return False
        self.translation = translation
        self.error = ""
        return True

    def fail(self, ticket: int, message: str) -> bool:
        """Take a failure if it is still the one being waited for."""
        if not self.is_wanted(ticket):
            return False
        self.error = message
        self.translation = None
        return True

    def wants(self, target: str) -> bool:
        """Whether picking ``target`` should ask again (not when it is already showing)."""
        return bool(target) and target != self.target
