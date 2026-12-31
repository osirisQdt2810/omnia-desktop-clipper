"""One panel's current request: which answer is still wanted, and what went wrong.

Both answer panels re-ask about the SAME selection — the correction panel's register toggle,
the translation panel's language picker — so two answers for one phrase can be in flight at
once, and the slow first one may land long after the user switched. The phrase cannot tell them
apart, so each request carries a ticket and only the latest is ever wanted.

Pure module (no PyQt6): the panels' states build on it and are tested headless.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class PanelRequest:
    """The selection a panel is asking about, and the ticket of the request it waits for."""

    #: The selected text the request is about.
    phrase: str = ""
    #: The message, when the request could not be answered.
    error: str = ""
    #: Which request the panel is waiting for. Only its answer is ever accepted.
    ticket: int = 0

    def begin(self, phrase: str) -> int:
        """Start a new request for ``phrase``, superseding any other; return its ticket."""
        self.ticket += 1
        self.phrase = phrase
        self.error = ""
        return self.ticket

    def abandon(self) -> None:
        """Stop waiting: whatever is in flight is no longer wanted."""
        self.ticket += 1

    def is_wanted(self, ticket: int) -> bool:
        """Whether an answer to the request ``ticket`` still belongs on screen."""
        return ticket == self.ticket
