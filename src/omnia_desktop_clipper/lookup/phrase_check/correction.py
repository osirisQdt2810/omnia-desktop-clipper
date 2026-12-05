"""What omnia says about one phrase: the fixes, each with its reason, and the rewrite.

Parsed tolerantly from the wire — a panel that raised on an unexpected shape would turn a
partial answer into no answer — and checked where it matters: the highlight runs must spell the
rewrite exactly, or the plain sentence is shown instead.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

#: How many fixes omnia says the panel should list. Every fix still arrives — the saved card is
#: built from the same answer, and the ones nobody had room for are the ones worth coming back
#: to — so this is a display limit and nothing is dropped on the way in.
DEFAULT_FIXES_SHOWN = 5

#: The registers a phrase can be judged in. Sent as-is; omnia decides when it is empty.
WRITTEN = "written"
SPOKEN = "spoken"
MODES = (WRITTEN, SPOKEN)


@dataclass(frozen=True)
class Fix:
    """One change, and why it was made."""

    before: str
    after: str
    why: str = ""
    kind: str = ""
    is_deletion: bool = False


@dataclass(frozen=True)
class Correction:
    """What omnia says about one phrase."""

    original: str
    rewritten: str
    mode: str = WRITTEN
    already_good: bool = False
    changed: bool = False
    fixes: tuple[Fix, ...] = ()
    #: ``((text, is_new), …)`` — joined in order it is exactly :attr:`rewritten`, so a panel
    #: rendering the runs cannot show a sentence nobody wrote.
    highlight: tuple[tuple[str, bool], ...] = field(default_factory=tuple)
    #: How many of :attr:`fixes` the panel should list, most important first. Not a cap on what
    #: arrived: a saved card keeps every one.
    shown: int = DEFAULT_FIXES_SHOWN

    @property
    def visible_fixes(self) -> tuple[Fix, ...]:
        """The fixes the panel lists — the first :attr:`shown`, in the order omnia ranked them."""
        limit = max(1, int(self.shown or DEFAULT_FIXES_SHOWN))
        return self.fixes[:limit]

    @property
    def hidden_fixes(self) -> int:
        """How many are being held back. Zero when everything is on screen."""
        return max(0, len(self.fixes) - len(self.visible_fixes))

    @property
    def has_changes(self) -> bool:
        """Whether there is anything to show as a fix."""
        return bool(self.fixes)


def _as_fix(raw: Any) -> Optional[Fix]:
    """One fix from the wire, or ``None`` when the entry is not one."""
    if not isinstance(raw, dict):
        return None
    return Fix(
        before=str(raw.get("before") or ""),
        after=str(raw.get("after") or ""),
        why=str(raw.get("why") or "").strip(),
        kind=str(raw.get("kind") or "").strip(),
        is_deletion=bool(raw.get("is_deletion")),
    )


def _as_runs(raw: Any, rewritten: str) -> tuple[tuple[str, bool], ...]:
    """The highlight runs from the wire, checked against the sentence they claim to be.

    A payload without them falls back to the plain sentence rather than to a guess: an older
    omnia, or one that could not diff, is better served by an unmarked rewrite than by this side
    inventing which words moved.

    A payload whose runs do NOT join back to ``rewritten`` falls back the same way. The panel
    renders the runs and the Copy button hands over ``rewritten``, so runs that disagree would
    put something on the clipboard other than the sentence on screen — and a user who pastes a
    correction they did not read is exactly who this feature is for.
    """
    runs: list[tuple[str, bool]] = []
    for entry in raw or ():
        if isinstance(entry, (list, tuple)) and entry:
            runs.append((str(entry[0]), bool(entry[1]) if len(entry) > 1 else False))
    if not runs or "".join(text for text, _new in runs) != rewritten:
        return ((rewritten, False),)
    return tuple(runs)


def to_correction(payload: dict[str, Any]) -> Correction:
    """Convert the service payload into dataclasses, tolerating missing keys.

    Tolerant on purpose: a panel that raised on an unexpected shape would turn a partial answer
    into no answer, and the parts that did arrive are still worth showing.
    """
    fixes = tuple(
        fix
        for fix in (_as_fix(raw) for raw in payload.get("fixes") or ())
        if fix is not None
    )
    rewritten = str(payload.get("rewritten") or "")
    return Correction(
        original=str(payload.get("original") or ""),
        rewritten=rewritten,
        mode=str(payload.get("mode") or WRITTEN),
        already_good=bool(payload.get("already_good")),
        changed=bool(payload.get("changed")),
        fixes=fixes,
        highlight=_as_runs(payload.get("highlight"), rewritten),
        shown=_as_shown(payload.get("shown")),
    )


def _as_shown(raw: Any) -> int:
    """How many fixes to list, from a payload that may not say.

    An older omnia sends no limit at all, and showing everything beats showing nothing — so the
    fallback is the default rather than zero.
    """
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return DEFAULT_FIXES_SHOWN
    return value if value > 0 else DEFAULT_FIXES_SHOWN
