"""Tests for parsing omnia's ``/check`` answer into a ``Correction``, with no Qt and no network.

What is checked here is the part a screenshot cannot: that the runs shown are always exactly the
sentence that arrived, that "nothing to change" is a different answer from "nothing came back",
and that the display limit hides nothing from the saved card.
"""

from __future__ import annotations

from omnia_desktop_clipper.lookup.phrase_check import (
    DEFAULT_FIXES_SHOWN,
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


class TestTheAnswer:
    def test_every_fix_arrives_in_order(self):
        correction = to_correction(_ANSWER)

        assert [fix.before for fix in correction.fixes] == ["have went", "for buy"]
        assert correction.fixes[0].why.startswith("A finished action")
        assert correction.fixes[0].kind == "grammar"

    def test_the_runs_join_back_to_exactly_the_rewrite(self):
        # The whole reason omnia computes them rather than each clipper diffing: two answers to
        # a question with one right one would have the two panels slowly disagree.
        correction = to_correction(_ANSWER)

        assert (
            "".join(text for text, _new in correction.highlight) == correction.rewritten
        )

    def test_a_payload_with_no_runs_falls_back_to_the_plain_sentence(self):
        correction = to_correction({"rewritten": "I went.", "fixes": []})

        assert correction.highlight == (("I went.", False),)

    def test_runs_that_do_not_spell_the_rewrite_are_refused(self):
        # The panel renders the RUNS and Copy hands over `rewritten`, so runs that disagree put
        # something on the clipboard other than the sentence on screen — and a user who pastes a
        # correction they did not read is exactly who this feature is for. Better unmarked and
        # honest than marked and wrong.
        correction = to_correction(
            {
                "rewritten": "I went to the shop.",
                "highlight": [["something else", True]],
            }
        )

        assert correction.highlight == (("I went to the shop.", False),)

    def test_runs_that_do_spell_it_are_kept_whole(self):
        correction = to_correction(
            {"rewritten": "I went.", "highlight": [["I ", False], ["went.", True]]}
        )

        assert correction.highlight == (("I ", False), ("went.", True))

    def test_an_entry_that_is_not_a_run_is_dropped_rather_than_crashing(self):
        correction = to_correction(
            {
                "rewritten": "I went.",
                "highlight": [["I ", False], "nope", ["went.", True]],
            }
        )

        assert correction.highlight == (("I ", False), ("went.", True))

    def test_a_fix_that_is_not_an_object_is_dropped(self):
        correction = to_correction(
            {"rewritten": "x", "fixes": [None, 3, {"before": "a"}]}
        )

        assert [fix.before for fix in correction.fixes] == ["a"]

    def test_a_deletion_is_flagged_as_one(self):
        # The panel says "(removed)" itself — the three parts of a change are styled separately,
        # so a single pre-joined string could not carry it, and `Fix.label` had no caller.
        correction = to_correction(
            {
                "rewritten": "x",
                "fixes": [{"before": "very", "after": "", "is_deletion": True}],
            }
        )

        assert correction.fixes[0].is_deletion is True
        assert correction.fixes[0].after == ""

    def test_an_empty_payload_is_an_answer_rather_than_an_exception(self):
        # A panel that raised on an unexpected shape turns a partial answer into no answer.
        correction = to_correction({})

        assert correction.rewritten == ""
        assert correction.fixes == ()
        assert correction.has_changes is False


class TestTheDisplayLimit:
    """The panel lists a few; every fix still arrives, because the card keeps them all."""

    def _many(self, shown=None):
        payload = {
            "rewritten": "I went.",
            "fixes": [{"before": str(i), "after": "x"} for i in range(6)],
        }
        if shown is not None:
            payload["shown"] = shown
        return to_correction(payload)

    def test_every_fix_arrives_whatever_the_limit(self):
        # The ones nobody had room for are exactly the ones worth coming back to, and the saved
        # card is built from the same answer.
        assert len(self._many(shown=2).fixes) == 6

    def test_only_the_first_few_are_listed(self):
        correction = self._many(shown=2)

        assert len(correction.visible_fixes) == 2
        assert correction.visible_fixes == correction.fixes[:2]

    def test_the_rest_are_counted(self):
        assert self._many(shown=2).hidden_fixes == 4

    def test_nothing_held_back_counts_zero(self):
        assert self._many(shown=99).hidden_fixes == 0

    def test_a_payload_with_no_limit_uses_the_default(self):
        # An older omnia. Showing a sensible number beats showing none.
        assert self._many().shown == DEFAULT_FIXES_SHOWN

    def test_a_nonsense_limit_does_not_hide_everything(self):
        for bad in (0, -3, "lots", None):
            assert self._many(shown=bad).shown == DEFAULT_FIXES_SHOWN, bad
            assert self._many(shown=bad).visible_fixes, bad
