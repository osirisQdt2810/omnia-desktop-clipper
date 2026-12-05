"""Tests for the correction panel's rules (``CorrectionState``), with no Qt in them.

That an answer for a request the user has moved on from is dropped, that the register toggle
re-asks only for the other register, that a save is remembered across redraws, and that the
marked rewrite cannot carry markup from the selected phrase.
"""

from __future__ import annotations

from omnia_desktop_clipper.lookup.phrase_check import (
    SPOKEN,
    WRITTEN,
    CorrectionState,
    mode_label,
    rich_rewrite,
    to_correction,
)

_ANSWER = {
    "original": "I have went to the shop for buy milk.",
    "rewritten": "I went to the shop to buy milk.",
    "mode": "written",
    "already_good": False,
    "changed": True,
    "fixes": [
        {
            "before": "have went",
            "after": "went",
            "why": "A finished action at a stated time takes the simple past.",
            "kind": "grammar",
            "is_deletion": False,
        },
        {
            "before": "for buy",
            "after": "to buy",
            "why": "Purpose takes “to”.",
            "kind": "word choice",
        },
    ],
    "highlight": [
        ["I ", False],
        ["went", True],
        [" to the shop ", False],
        ["to buy", True],
        [" milk.", False],
    ],
}


class TestTheCorrectionState:
    """The panel's rules, which is where the interesting failures live."""

    def test_a_fresh_request_shows_the_register_it_asked_for(self):
        state = CorrectionState()
        state.start("I have went.", SPOKEN)

        assert state.mode == SPOKEN
        assert state.waiting is True

    def test_an_empty_request_waits_in_the_default_register(self):
        state = CorrectionState()
        state.start("I have went.", "")

        assert state.mode == WRITTEN

    def test_the_answer_s_own_register_is_adopted(self):
        # Invisible until one press later: the toggle compares against what the panel THINKS it
        # is in, so a stale value makes the lit button do nothing and the unlit one re-ask for
        # what is already on screen.
        state = CorrectionState()
        ticket = state.start("I have went.", "")  # omnia decides

        state.accept(ticket, to_correction({**_ANSWER, "mode": "spoken"}))

        assert state.mode == SPOKEN
        assert state.wants(WRITTEN) is True
        assert state.wants(SPOKEN) is False

    def test_an_answer_for_an_abandoned_request_is_dropped(self):
        # The register toggle re-asks with the SAME phrase, so the phrase cannot tell them
        # apart. Without the ticket the slow first answer lands twenty seconds late, reverts the
        # panel, and flips the toggle back under the reader.
        state = CorrectionState()
        slow = state.start("I have went.", "")
        state.start("I have went.", SPOKEN)
        state.accept(
            state.ticket, to_correction({**_ANSWER, "rewritten": "THE NEW ONE"})
        )

        landed = state.accept(
            slow, to_correction({**_ANSWER, "rewritten": "THE OLD ONE"})
        )

        assert landed is False
        assert state.correction is not None
        assert state.correction.rewritten == "THE NEW ONE"

    def test_a_late_failure_cannot_wipe_the_answer_on_screen_either(self):
        state = CorrectionState()
        slow = state.start("I have went.", "")
        current = state.start("I have went.", SPOKEN)
        state.accept(current, to_correction(_ANSWER))

        landed = state.fail(slow, "Anki did not answer in time.")

        assert landed is False
        assert state.error == ""
        assert state.correction is not None

    def test_pressing_the_register_already_showing_does_nothing(self):
        state = CorrectionState()
        ticket = state.start("x", "")
        state.accept(ticket, to_correction({**_ANSWER, "mode": "written"}))

        assert state.wants(WRITTEN) is False

    def test_an_explanation_opens_and_closes_on_its_own(self):
        state = CorrectionState()
        state.toggle_explanation(1)

        assert state.open_explanations == {1}

        state.toggle_explanation(1)

        assert state.open_explanations == set()

    def test_a_new_answer_closes_every_explanation(self):
        # They are indexes into the PREVIOUS list of fixes; left open across an answer they
        # would expand whichever fix happens to sit at that position now.
        state = CorrectionState()
        ticket = state.start("x", "")
        state.accept(ticket, to_correction(_ANSWER))
        state.toggle_explanation(0)

        second = state.start("x", SPOKEN)
        state.accept(second, to_correction(_ANSWER))

        assert state.open_explanations == set()


class TestTheMarkedRewrite:
    def test_only_the_changed_runs_are_marked(self):
        rich = rich_rewrite(to_correction(_ANSWER))

        assert "<b" in rich
        assert rich.count("<b") == 2, "it marked words nobody changed"

    def test_the_marked_text_still_reads_as_the_rewrite(self):
        import re

        correction = to_correction(_ANSWER)

        plain = re.sub(r"<[^>]+>", "", rich_rewrite(correction))

        assert plain == correction.rewritten

    def test_a_phrase_carrying_markup_cannot_reach_the_panel_as_markup(self):
        # The phrase is whatever the user selected in some other application, and the rewrite is
        # a model's prose. Both are interpolated into rich text.
        correction = to_correction(
            {
                "rewritten": "<img src=x> and <b>bold</b>",
                "highlight": [["<img src=x>", True], [" and <b>bold</b>", False]],
            }
        )

        rich = rich_rewrite(correction)

        assert "<img" not in rich
        assert "&lt;img" in rich
        assert "<b style=" in rich, "the marking itself must survive the escaping"

    def test_nothing_at_all_renders_as_nothing(self):
        assert rich_rewrite(None) == ""

    def test_a_register_nobody_recognises_still_has_a_label(self):
        assert mode_label("shouted") == "Writing"
        assert mode_label(SPOKEN) == "Speaking"


class TestRememberingASave:
    """The panel's side of it — state, not a label written onto a button."""

    def test_a_fresh_request_has_not_been_saved(self):
        state = CorrectionState()
        state.start("x", WRITTEN)

        assert state.is_saved is False
        assert state.saved == ""

    def test_keeping_it_records_what_anki_said(self):
        state = CorrectionState()
        state.start("x", WRITTEN)

        state.keep("Saved to Omnia::Phrase Check.")

        assert state.is_saved is True
        assert state.saved == "Saved to Omnia::Phrase Check."

    def test_a_save_with_no_sentence_still_counts_as_saved(self):
        state = CorrectionState()
        state.keep("")

        assert state.is_saved is True

    def test_a_new_request_forgets_it(self):
        # A different answer is a different card. A disabled "Saved" button over a correction
        # nobody has kept would be a lie about the collection.
        state = CorrectionState()
        state.start("x", WRITTEN)
        state.keep("Saved.")

        state.start("x", SPOKEN)

        assert state.is_saved is False
