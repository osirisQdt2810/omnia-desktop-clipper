"""What a ``/generate`` request answered, field by field — and how it changes the card on screen.

Partial success is the normal outcome: one field has no rule, another is waiting on a field that
has not been generated yet. Every field comes back with its own status and message, and
:meth:`GenerateOutcome.applied_to` folds only the generated ones into the card the panel shows.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass

from ..search import LookupCardView, LookupFieldView

# A field regenerated successfully. Everything else is a reason, not a result.
STATUS_GENERATED = "generated"

# Plain-English renderings of the status/state names omnia sends, used ONLY when it sends no
# message of its own. Its message is the good one ("needs Definition"); these keep a bare
# status from reaching the user as a bare status.
_STATUS_HINTS = {
    "generated": "Generated.",
    "ready": "Ready to generate.",
    "skipped": "Skipped — nothing to do for this field.",
    "blocked": "Waiting on another field.",
    "error": "Generation failed.",
    "no_rule": "No generation rule is set for this field.",
    "rule_off": "This field's generation rule is switched off.",
    "not_generatable": "Omnia cannot generate this field.",
    "unavailable": "Not available right now.",
}


def describe_status(status: str) -> str:
    """Return a readable sentence for a field status/state name.

    Unknown names are returned as-is rather than swallowed: a status this build has never
    heard of is still more useful on screen than silence.
    """
    return _STATUS_HINTS.get(status, status)


@dataclass(frozen=True)
class FieldGeneration:
    """What happened to ONE field, as omnia reports it."""

    field: str
    status: str
    message: str = ""
    text: str = ""
    audio: tuple[str, ...] = ()
    images: tuple[str, ...] = ()

    @property
    def generated(self) -> bool:
        """Whether this field actually changed."""
        return self.status == STATUS_GENERATED

    @property
    def display_message(self) -> str:
        """The line to show on the field: omnia's message, else a rendering of the status."""
        return self.message.strip() or describe_status(self.status)


@dataclass(frozen=True)
class GenerateOutcome:
    """The whole answer for one ``/generate`` request."""

    note_id: int
    results: tuple[FieldGeneration, ...] = ()
    #: The field names THIS request asked for; empty means it asked for the whole note.
    #: Carried because several fields of one note may be generating at once — a whole-note
    #: request and a single-field one, or two single-field ones — and an answer must settle
    #: only its own, or the first one back declares the others unanswered while they are still
    #: running.
    requested: tuple[str, ...] = ()

    @property
    def fields(self) -> tuple[str, ...]:
        """The field names the answer speaks about (in the order omnia listed them)."""
        return tuple(result.field for result in self.results)

    def messages(self) -> dict[str, str]:
        """Field name -> the reason to show, for every field that did NOT generate.

        A generated field says nothing: its new content IS the message.
        """
        return {
            result.field: result.display_message
            for result in self.results
            if not result.generated
        }

    def applied_to(self, card: LookupCardView) -> LookupCardView:
        """Return ``card`` with the generated fields replaced — and nothing else touched.

        Only fields this answer NAMES and reports as ``generated`` change. A field omnia
        skipped keeps what it had (its reason is shown separately), and a name the card does
        not have is ignored rather than invented: the panel renders omnia's field list, and a
        row that appeared out of a generate answer would have no place in the note it came from.
        """
        updates = {result.field: result for result in self.results if result.generated}
        if not updates:
            return card
        fields = tuple(
            (
                _updated_field(existing, updates[existing.name])
                if existing.name in updates
                else existing
            )
            for existing in card.fields
        )
        return dataclasses.replace(card, fields=fields)


def _updated_field(
    existing: LookupFieldView, result: FieldGeneration
) -> LookupFieldView:
    """Fold one generated result into the field view the panel is rendering."""
    return dataclasses.replace(
        existing,
        text=result.text,
        audio=result.audio,
        images=result.images,
        # It has content now, and it plainly can be generated — say so, or the row would keep
        # offering the reason it could not be filled while showing that it has been.
        empty=not (result.text or result.audio or result.images),
        state="ready",
    )
