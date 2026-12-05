"""What omnia's word-lookup service answers, as plain display-ready dataclasses.

omnia has already cleaned, classified and ranked everything here; the panel only renders it.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class LookupFieldView:
    """One field of a matched note, already cleaned and classified by omnia.

    ``empty`` and ``state`` are what makes a field actionable rather than merely readable:
    a never-filled field is the one the user most wants to regenerate, and ``state`` says
    whether omnia *could* — ``ready``, or one of ``no_rule`` / ``rule_off`` /
    ``not_generatable`` / ``blocked`` / ``unavailable``. Both default to the permissive
    reading so an older omnia (which sends neither) still offers the button and lets the
    service itself give the reason.
    """

    name: str
    text: str
    kind: str = "text"
    audio: tuple[str, ...] = ()
    images: tuple[str, ...] = ()
    empty: bool = False
    state: str = "ready"

    @property
    def is_empty(self) -> bool:
        """Whether there is nothing in this field (omnia says so, or nothing arrived)."""
        return self.empty or not (self.text or self.audio or self.images)


@dataclass(frozen=True)
class LookupCardView:
    """A matched note, already display-ready."""

    note_id: int
    title: str
    note_type: str = ""
    deck: str = ""
    tags: tuple[str, ...] = ()
    state: str = "new"
    interval_days: int = 0
    reps: int = 0
    lapses: int = 0
    fields: tuple[LookupFieldView, ...] = ()


@dataclass
class LookupView:
    """The whole answer for one word."""

    word: str
    cards: list[LookupCardView] = field(default_factory=list)
    truncated: bool = False
    # Whether omnia will accept a regeneration request at all (Smart Notes' "Regenerate from
    # clippers" option). Defaults to False: an omnia too old to answer the question has no
    # /generate route either, so offering an enabled button would only produce a failure.
    can_regenerate: bool = False
    # WHY it will not, when it will not: ``"off"`` (the checkbox), ``"unavailable"`` (Smart
    # Notes itself is disabled, so that checkbox is not on screen to be ticked), or ``""``.
    # The two need different sentences — one of them names a control the user cannot reach —
    # and an omnia too old to say which leaves this empty.
    regenerate_reason: str = ""

    @property
    def found(self) -> bool:
        return bool(self.cards)
