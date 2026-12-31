"""Tests for the translation panel's rules (``TranslationState``), with no Qt in them."""

from __future__ import annotations

from omnia_desktop_clipper.lookup.translation import Translation, TranslationState


class TestTheTranslationState:
    def test_a_request_with_no_language_waits_in_the_default_one(self):
        state = TranslationState()
        state.start("Hello.", "")

        assert state.target == "Vietnamese"
        assert state.translation is None and state.source == ""

    def test_an_answer_for_an_earlier_language_is_dropped(self):
        state = TranslationState()
        slow = state.start("Hello.", "Vietnamese")
        latest = state.start("Hello.", "French")

        assert state.accept(latest, Translation("Bonjour.", "English"))
        assert not state.accept(slow, Translation("Xin chào.", "English"))
        assert state.translation == Translation("Bonjour.", "English")
        assert state.target == "French"

    def test_a_late_failure_does_not_replace_a_good_answer(self):
        state = TranslationState()
        slow = state.start("Hello.", "Vietnamese")
        latest = state.start("Hello.", "French")
        state.accept(latest, Translation("Bonjour."))

        assert not state.fail(slow, "Anki did not answer in time.")
        assert state.error == "" and state.translation is not None

    def test_picking_the_language_on_screen_asks_nothing(self):
        state = TranslationState()
        state.start("Hello.", "French")

        assert not state.wants("French")
        assert state.wants("Thai")
