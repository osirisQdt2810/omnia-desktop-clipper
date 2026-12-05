"""Tests for ``LookupPanelState``: which result and which note the lookup panel is showing.

No Qt — this is the bookkeeping half of the panel, and it runs on every platform, including the
headless Linux runner where the widget tests beside it skip.
"""

from __future__ import annotations

from omnia_desktop_clipper.lookup.regeneration import FieldGeneration, GenerateOutcome
from omnia_desktop_clipper.lookup.search import (
    LookupCardView,
    LookupFieldView,
    LookupView,
)
from omnia_desktop_clipper.ui.lookup_panel import LookupPanelState


def _view() -> LookupView:
    return LookupView(
        word="plunge",
        cards=[
            LookupCardView(
                note_id=1,
                title="plunge",
                fields=(LookupFieldView(name="Definition", text="", empty=True),),
            ),
            LookupCardView(note_id=2, title="plunge (verb)"),
        ],
    )


class TestWhatIsOnScreen:
    def test_nothing_is_shown_before_a_result(self) -> None:
        state = LookupPanelState()

        assert state.shown_card() is None
        assert state.index_of(1) is None and state.card(1) is None

    def test_a_result_starts_at_its_top_hit_and_remembers_where_it_opened(self) -> None:
        state = LookupPanelState()

        state.show(_view(), (40, 60))

        assert state.word == "plunge"
        assert state.shown_card().note_id == 1
        assert state.position == (40, 60)

    def test_stepping_to_another_match_shows_it(self) -> None:
        state = LookupPanelState()
        state.show(_view(), (0, 0))

        assert state.switch_to(1) is True
        assert state.shown_card().note_id == 2

    def test_stepping_past_the_matches_changes_nothing(self) -> None:
        state = LookupPanelState()
        state.show(_view(), (0, 0))

        assert state.switch_to(2) is False
        assert state.switch_to(-1) is False
        assert state.shown_card().note_id == 1


class TestFoldingInARegeneration:
    def test_an_answer_updates_the_note_it_names_even_off_screen(self) -> None:
        state = LookupPanelState()
        state.show(_view(), (0, 0))
        state.switch_to(1)

        applied = state.apply(
            1,
            GenerateOutcome(
                note_id=1,
                results=(
                    FieldGeneration(
                        field="Definition", status="generated", text="to dive"
                    ),
                ),
            ),
        )

        assert applied is True
        assert state.card(1).fields[0].text == "to dive"
        assert state.shown_card().note_id == 2, "the answer must not move the switcher"

    def test_an_answer_for_a_note_never_shown_is_refused(self) -> None:
        state = LookupPanelState()
        state.show(_view(), (0, 0))

        assert state.apply(999, GenerateOutcome(note_id=999)) is False
