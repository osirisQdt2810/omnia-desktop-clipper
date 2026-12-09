"""The lookup panel as a widget: what it draws for each answer, and what its controls ask for.

Everything the panel DECIDES about regeneration is tested against ``RegenerationState`` with no
widget involved. What only shows up here is the widget doing what those decisions say — a
button that is disabled, a row that is redrawn when an answer lands, a click that reaches the
right callback — and that is exactly the layer a restructuring of the panel can quietly break.

Asserted through what is on screen (label text, button text, which callback fired), never
through private attributes, so the same tests hold whatever the panel is split into.

Skipped where ``QtWidgets`` cannot load — a headless Linux runner has no ``libEGL``, and asking
for a widget there is an ImportError at COLLECTION time, which fails the whole suite rather than
skipping one file. macOS and Windows run this for real.
"""

from __future__ import annotations

import pytest

from conftest import requires_qt_widgets

# BEFORE the imports below, which is the whole point: they pull in QtWidgets, so a module that
# imported them first would raise at collection rather than skip. Hence the E402s.
requires_qt_widgets()

from omnia_desktop_clipper.lookup.regeneration import (  # noqa: E402
    FieldGeneration,
    GenerateOutcome,
)
from omnia_desktop_clipper.lookup.search import (  # noqa: E402
    LookupCardView,
    LookupFieldView,
    LookupView,
)
from omnia_desktop_clipper.ui.lookup_panel import LookupPanel  # noqa: E402

_NOTE = 1725638400123
_OTHER = 1725638400456


def _card(
    note_id: int = _NOTE, title: str = "serendipity", **overrides
) -> LookupCardView:
    fields = overrides.pop(
        "fields",
        (
            LookupFieldView(name="Definition", text="a happy accident"),
            LookupFieldView(name="Example", text="", empty=True),
        ),
    )
    return LookupCardView(
        note_id=note_id,
        title=title,
        note_type="Vocab",
        deck="English::Words",
        state="review",
        interval_days=12,
        reps=7,
        lapses=1,
        fields=fields,
        **overrides,
    )


def _view(
    *cards: LookupCardView, can_regenerate: bool = True, reason: str = ""
) -> LookupView:
    return LookupView(
        word="serendipity",
        cards=list(cards),
        can_regenerate=can_regenerate,
        regenerate_reason=reason,
    )


class _Calls:
    """Records every callback the panel makes, by name."""

    def __init__(self) -> None:
        self.added = 0
        self.opened: list[int] = []
        self.generated: list[tuple] = []
        self.media: list[tuple] = []

    def add(self) -> None:
        self.added += 1

    def open(self, note_id: int) -> None:
        self.opened.append(note_id)

    def generate(self, note_id: int, fields) -> None:
        self.generated.append((note_id, fields))

    def request_media(self, filename: str, on_ready) -> None:
        self.media.append((filename, on_ready))


@pytest.fixture
def calls() -> _Calls:
    return _Calls()


@pytest.fixture
def panel(qapp, calls):
    widget = LookupPanel(
        on_add=calls.add,
        on_open_in_anki=calls.open,
        request_media=calls.request_media,
        on_generate=calls.generate,
    )
    yield widget
    widget.hide()
    widget.deleteLater()


def _said(panel) -> str:
    """Everything the panel currently has on screen, as text."""
    from PyQt6.QtWidgets import QLabel

    return " ".join(label.text() for label in panel.findChildren(QLabel))


def _buttons(panel) -> list:
    from PyQt6.QtWidgets import QPushButton

    return panel.findChildren(QPushButton)


def _button(panel, text: str):
    matches = [button for button in _buttons(panel) if button.text() == text]
    assert matches, f"no {text!r} button among {[b.text() for b in _buttons(panel)]}"
    return matches[0]


def _field_buttons(panel) -> list:
    return [b for b in _buttons(panel) if b.objectName() == "fieldGenerate"]


class TestTheStates:
    def test_loading_says_what_it_is_looking_for(self, panel):
        panel.show_loading("serendipity", (100, 100))

        assert panel.isVisible()
        assert "Looking up “serendipity”…" in _said(panel)

    def test_an_error_is_shown_as_the_reason(self, panel):
        panel.show_error("serendipity", "Anki is not running.", (100, 100))

        assert "Lookup unavailable" in _said(panel)
        assert "Anki is not running." in _said(panel)

    def test_not_found_offers_to_add_and_adding_closes_the_panel(self, panel, calls):
        panel.show_result(_view(), (100, 100))

        assert "No card for this word in your collection yet." in _said(panel)
        _button(panel, "Add to Anki").click()

        assert calls.added == 1
        assert not panel.isVisible()

    def test_a_found_card_shows_its_word_state_and_scheduling(self, panel):
        panel.show_result(_view(_card()), (100, 100))
        said = _said(panel)

        assert "serendipity" in said
        assert "Review" in said
        assert "12d interval" in said and "7 reviews" in said and "1 lapses" in said
        # The deck's leaf, not its whole path.
        assert "Words" in said
        assert "a happy accident" in said
        assert "Empty" in said

    def test_the_panel_never_grows_past_its_maximum(self, panel):
        many = tuple(
            LookupFieldView(name=f"Field {i}", text="long text " * 40)
            for i in range(30)
        )
        panel.show_result(_view(_card(fields=many)), (100, 100))

        assert panel.height() <= 560

    def test_losing_activation_hides_it(self, panel):
        from PyQt6.QtCore import QEvent

        panel.show_loading("serendipity", (100, 100))
        panel.event(QEvent(QEvent.Type.WindowDeactivate))

        assert not panel.isVisible()


class TestTheSwitcher:
    def test_one_match_has_no_switcher(self, panel):
        panel.show_result(_view(_card()), (100, 100))

        assert not [b for b in _buttons(panel) if b.objectName().startswith("segment")]

    def test_stepping_to_another_match_shows_it(self, panel):
        panel.show_result(_view(_card(), _card(_OTHER, title="fortuity")), (100, 100))
        segments = [b for b in _buttons(panel) if b.objectName().startswith("segment")]

        assert [b.text() for b in segments] == ["serendipity", "fortuity"]
        assert segments[0].objectName() == "segmentActive"
        segments[1].click()

        active = [b for b in _buttons(panel) if b.objectName() == "segmentActive"]
        assert [b.text() for b in active] == ["fortuity"]


class TestRegeneration:
    def test_every_field_offers_its_button_when_omnia_allows_it(self, panel):
        panel.show_result(_view(_card()), (100, 100))
        buttons = _field_buttons(panel)

        assert len(buttons) == 2
        assert all(b.isEnabled() and b.text() == "↻" for b in buttons)
        assert "Regenerate Definition" in buttons[0].toolTip()
        assert "Generate Example" in buttons[1].toolTip()

    def test_a_refusal_disables_the_buttons_and_names_the_remedy(self, panel):
        panel.show_result(_view(_card(), can_regenerate=False), (100, 100))

        buttons = _field_buttons(panel)
        assert buttons and not any(b.isEnabled() for b in buttons)
        assert "Regenerate from clippers" in buttons[0].toolTip()
        assert not _button(panel, "↻ Generate all").isEnabled()

    def test_one_field_asks_for_that_field_and_spins(self, panel, calls):
        panel.show_result(_view(_card()), (100, 100))

        _field_buttons(panel)[1].click()

        assert calls.generated == [(_NOTE, ["Example"])]
        spinning = _field_buttons(panel)[1]
        assert not spinning.isEnabled() and spinning.text() != "↻"
        assert "Generating…" in _said(panel)

    def test_generate_all_asks_for_the_whole_note(self, panel, calls):
        panel.show_result(_view(_card()), (100, 100))

        _button(panel, "↻ Generate all").click()

        assert calls.generated == [(_NOTE, None)]
        assert not any(b.isEnabled() for b in _field_buttons(panel))

    def test_an_answer_redraws_the_row_with_its_new_content(self, panel, calls):
        panel.show_result(_view(_card()), (100, 100))
        _field_buttons(panel)[1].click()

        panel.apply_generation(
            _NOTE,
            GenerateOutcome(
                note_id=_NOTE,
                results=(
                    FieldGeneration(
                        field="Example", status="generated", text="by sheer luck"
                    ),
                ),
                requested=("Example",),
            ),
        )

        assert "by sheer luck" in _said(panel)
        assert "Generating…" not in _said(panel)
        assert all(b.isEnabled() and b.text() == "↻" for b in _field_buttons(panel))

    def test_a_field_that_did_not_generate_says_why(self, panel):
        panel.show_result(_view(_card()), (100, 100))
        _field_buttons(panel)[1].click()

        panel.apply_generation(
            _NOTE,
            GenerateOutcome(
                note_id=_NOTE,
                results=(
                    FieldGeneration(
                        field="Example", status="blocked", message="needs Definition"
                    ),
                ),
                requested=("Example",),
            ),
        )

        assert "needs Definition" in _said(panel)

    def test_a_request_that_never_ran_reports_on_its_fields(self, panel):
        panel.show_result(_view(_card()), (100, 100))
        _field_buttons(panel)[0].click()

        panel.report_generation_failure(_NOTE, "Anki closed.", ("Definition",))

        assert "Anki closed." in _said(panel)
        assert all(b.isEnabled() for b in _field_buttons(panel))

    def test_an_answer_for_a_note_never_shown_is_dropped(self, panel):
        panel.show_result(_view(_card()), (100, 100))

        panel.apply_generation(
            999,
            GenerateOutcome(
                note_id=999,
                results=(
                    FieldGeneration(field="Example", status="generated", text="x"),
                ),
            ),
        )

        assert "Empty" in _said(panel)

    def test_a_new_lookup_forgets_the_running_fields(self, panel):
        panel.show_result(_view(_card()), (100, 100))
        _field_buttons(panel)[0].click()

        panel.show_loading("serendipity", (100, 100))
        panel.show_result(_view(_card()), (100, 100))

        assert all(b.isEnabled() and b.text() == "↻" for b in _field_buttons(panel))


class TestTheFooter:
    def test_open_in_anki_names_the_note_on_screen(self, panel, calls):
        panel.show_result(_view(_card(), _card(_OTHER, title="fortuity")), (100, 100))
        next(b for b in _buttons(panel) if b.text() == "fortuity").click()

        _button(panel, "Open in Anki").click()

        assert calls.opened == [_OTHER]

    def test_without_the_seams_there_is_no_footer(self, qapp):
        bare = LookupPanel()
        try:
            bare.show_result(_view(_card()), (100, 100))
            texts = [b.text() for b in _buttons(bare)]
            assert "Open in Anki" not in texts
            assert "↻ Generate all" not in texts
            assert not _field_buttons(bare)
        finally:
            bare.hide()
            bare.deleteLater()


class TestMedia:
    def _media_card(self) -> LookupCardView:
        return _card(
            fields=(
                LookupFieldView(name="Audio", text="", audio=("word.mp3",)),
                LookupFieldView(name="Picture", text="", images=("cat.png",)),
            )
        )

    def test_audio_is_fetched_on_demand_and_a_failure_is_said(self, panel, calls):
        panel.show_result(_view(self._media_card()), (100, 100))
        play = _button(panel, "▶ Play")

        play.click()

        assert calls.media[0][0] == "word.mp3"
        assert play.text() == "…" and not play.isEnabled()
        calls.media[0][1](None)
        assert play.text() == "unavailable"
        assert "did not return word.mp3" in play.toolTip()

    def test_an_image_that_is_missing_says_so(self, panel, calls):
        panel.show_result(_view(self._media_card()), (100, 100))

        _button(panel, "🖼 Show image").click()

        assert calls.media[0][0] == "cat.png"
        calls.media[0][1](None)
        assert "Image not found in Anki" in _said(panel)

    def test_an_image_that_will_not_decode_says_so(self, panel, calls):
        panel.show_result(_view(self._media_card()), (100, 100))

        _button(panel, "🖼 Show image").click()
        calls.media[0][1](b"definitely not a picture")

        assert "Image format not supported" in _said(panel)

    def test_without_a_fetcher_media_is_only_a_badge(self, qapp):
        bare = LookupPanel()
        try:
            bare.show_result(_view(self._media_card()), (100, 100))
            assert "🔊 1 audio" in _said(bare)
            assert "🖼 1 image" in _said(bare)
        finally:
            bare.hide()
            bare.deleteLater()


class TestOmniasSwitches:
    """What omnia's Clippers page lets the panel offer: "Add to Anki", and regenerating."""

    def test_regenerate_switched_off_takes_every_regenerate_control_away(self, panel):
        panel.set_offers(add_note=True, regenerate=False)

        panel.show_result(_view(_card()), (100, 100))

        assert _field_buttons(panel) == []
        assert "↻ Generate all" not in [b.text() for b in _buttons(panel)]
        assert "Open in Anki" in [b.text() for b in _buttons(panel)]

    def test_new_notes_switched_off_takes_add_to_anki_away(self, panel):
        panel.set_offers(add_note=False, regenerate=True)

        panel.show_result(_view(), (100, 100))

        assert "No card for this word in your collection yet." in _said(panel)
        assert "Add to Anki" not in [b.text() for b in _buttons(panel)]

    def test_both_come_back_when_switched_on_again(self, panel):
        panel.set_offers(add_note=False, regenerate=False)
        panel.set_offers(add_note=True, regenerate=True)

        panel.show_result(_view(_card()), (100, 100))

        assert len(_field_buttons(panel)) == 2
