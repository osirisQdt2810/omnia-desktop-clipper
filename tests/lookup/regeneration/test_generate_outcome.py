"""Tests for a ``/generate`` answer: what each field says, and how it changes the card on screen.

Partial success is the normal outcome, so what matters is that a field's reason survives intact
to the row it belongs on, and that folding an answer into the card touches only the fields it
names as generated.
"""

from __future__ import annotations

from omnia_desktop_clipper.lookup.regeneration import (
    FieldGeneration,
    GenerateClient,
    GenerateOutcome,
    describe_status,
)
from omnia_desktop_clipper.lookup.search import LookupCardView, LookupFieldView

_ANSWER = {
    "note_id": 123,
    "results": [
        {
            "field": "Definition",
            "status": "generated",
            "message": "",
            "text": "to move down quickly",
            "audio": [],
            "images": [],
        },
        {"field": "Audio", "status": "blocked", "message": "needs Definition"},
    ],
}


def _client(answer=None, seen=None):
    """A client whose transport records the call and replies with ``answer``."""

    def transport(url, body, headers):
        if seen is not None:
            seen.append({"url": url, "body": body, "headers": headers})
        return {} if answer is None else answer

    return GenerateClient("http://127.0.0.1:8766", transport=transport)


class TestApplyingTheAnswerToTheCard:
    """A ``/generate`` result updates ONLY the fields it names."""

    @staticmethod
    def _card() -> LookupCardView:
        return LookupCardView(
            note_id=123,
            title="plunge",
            fields=(
                LookupFieldView(name="Word", text="plunge"),
                LookupFieldView(name="Definition", text="", empty=True, state="ready"),
                LookupFieldView(name="Audio", text="", empty=True, state="blocked"),
            ),
        )

    def test_only_the_named_generated_field_changes(self) -> None:
        card = self._card()

        updated = _client(_ANSWER).generate(123).applied_to(card)

        assert updated.fields[1].text == "to move down quickly"
        assert updated.fields[0] == card.fields[0]  # untouched, same object
        assert updated.fields[2] == card.fields[2]  # blocked: keeps what it had

    def test_a_field_that_did_not_generate_keeps_its_content(self) -> None:
        """A "blocked" result carries no text; writing it would ERASE the field."""
        card = self._card()
        answer = {"results": [{"field": "Word", "status": "blocked", "text": ""}]}

        updated = _client(answer).generate(123).applied_to(card)

        assert updated.fields[0].text == "plunge"

    def test_a_generated_field_stops_reading_as_empty(self) -> None:
        card = self._card()

        updated = _client(_ANSWER).generate(123).applied_to(card)

        assert updated.fields[1].is_empty is False
        assert updated.fields[1].state == "ready"

    def test_generated_media_replaces_the_old_media(self) -> None:
        card = self._card()
        answer = {
            "results": [
                {"field": "Audio", "status": "generated", "audio": ["plunge.mp3"]}
            ]
        }

        updated = _client(answer).generate(123).applied_to(card)

        assert updated.fields[2].audio == ("plunge.mp3",)
        assert updated.fields[2].is_empty is False

    def test_a_field_the_card_does_not_have_is_ignored(self) -> None:
        """The panel renders omnia's field list; a row conjured from an answer has no place."""
        card = self._card()
        answer = {"results": [{"field": "Ghost", "status": "generated", "text": "boo"}]}

        updated = _client(answer).generate(123).applied_to(card)

        assert [f.name for f in updated.fields] == ["Word", "Definition", "Audio"]

    def test_an_answer_with_nothing_generated_leaves_the_card_alone(self) -> None:
        card = self._card()
        answer = {"results": [{"field": "Definition", "status": "no_rule"}]}

        assert _client(answer).generate(123).applied_to(card) is card

    def test_the_original_card_is_not_mutated(self) -> None:
        """The panel keeps the whole result in hand; a switcher hop must not see half an edit."""
        card = self._card()

        _client(_ANSWER).generate(123).applied_to(card)

        assert card.fields[1].text == ""


class TestValueObjects:
    def test_describe_status_covers_the_field_states_too(self) -> None:
        """The panel reuses it for a field's state, so both vocabularies must be in the map."""
        for state in (
            "ready",
            "no_rule",
            "rule_off",
            "not_generatable",
            "blocked",
            "unavailable",
        ):
            assert describe_status(state) != state

    def test_display_message_prefers_omnias_words(self) -> None:
        result = FieldGeneration(
            field="F", status="blocked", message="needs Definition"
        )

        assert result.display_message == "needs Definition"

    def test_an_empty_outcome_has_nothing_to_say(self) -> None:
        outcome = GenerateOutcome(note_id=1)

        assert outcome.fields == () and outcome.messages() == {}
