"""Tests for ``LookupController``: the panels open for the pending selection, and nothing else.

What is checked is the routing the tray app used to do inline: a magnifier hint is only shown
for the word still on screen, a new selection dismisses both panels and abandons a check, and a
click with no selection opens nothing. No request reaches the network — the service's own
signals are emitted directly.

Skipped where ``QtWidgets`` cannot load (the controller builds both panels).
"""

from __future__ import annotations

import pytest

from conftest import requires_qt_widgets

# BEFORE the imports below: they pull in QtWidgets. Hence the E402s.
requires_qt_widgets()

from omnia_desktop_clipper.app import LookupController  # noqa: E402
from omnia_desktop_clipper.settings import Config  # noqa: E402


class _Capture:
    def __init__(self, word=""):
        self.pending_word = word
        self.gesture_pos = (100, 100)
        self.added = 0

    def add_pending(self):
        self.added += 1


@pytest.fixture
def make(qapp):
    made = []

    def build(word=""):
        capture = _Capture(word)
        controller = LookupController(
            # Port 9 (discard): nothing here may reach a real service.
            config=Config(lookup_url="http://127.0.0.1:9"),
            client=None,
            notify=lambda *_args: None,
            capture=capture,
        )
        hints: list = []
        controller.hint.connect(lambda count, w: hints.append((count, w)))
        made.append(controller)
        return controller, hints

    yield build
    for controller in made:
        controller._lookup_panel.hide()
        controller._correction_panel.hide()
        controller._translation_panel.hide()


class TestTheMagnifierHint:
    def test_a_probe_for_the_word_on_screen_is_shown(self, make) -> None:
        controller, hints = make("fox")

        controller._service.probed.emit("fox", 3)

        assert hints == [(3, "fox")]

    def test_an_unknown_count_is_the_neutral_look(self, make) -> None:
        controller, hints = make("fox")

        controller._service.probed.emit("fox", -1)

        assert hints == [(None, "fox")]

    def test_a_probe_for_a_word_the_user_left_is_dropped(self, make) -> None:
        controller, hints = make("cat")

        controller._service.probed.emit("fox", 3)

        assert hints == []


class TestOpeningThePanels:
    def test_with_no_selection_nothing_opens(self, make) -> None:
        controller, _hints = make("")

        controller.open_lookup()
        controller.open_check()

        assert not controller._lookup_panel.isVisible()
        assert not controller._correction_panel.isVisible()

    def test_opening_the_check_closes_the_lookup(self, make) -> None:
        controller, _hints = make("fox")
        controller._lookup_panel.show_loading("fox", (100, 100))

        controller.open_check()

        assert not controller._lookup_panel.isVisible()
        assert controller._correction_panel.isVisible()

    def test_a_new_selection_dismisses_both(self, make) -> None:
        controller, _hints = make("fox")
        controller.open_check()

        controller.dismiss()

        assert not controller._lookup_panel.isVisible()
        assert not controller._correction_panel.isVisible()


class TestOmniasSwitches:
    def test_they_reach_the_panel_and_the_pill(self, make) -> None:
        from omnia_desktop_clipper.lookup.features import ClipperFeatures

        controller, _hints = make("run")
        heard: list = []
        controller.features.connect(heard.append)
        switches = ClipperFeatures(add_note=False, regenerate=False)

        controller._on_features(switches)

        assert heard == [switches]
        assert controller._lookup_panel._offer_add is False
        assert controller._lookup_panel._offer_generate is False
        assert controller._lookup_panel._fields.offer_generate is False


class TestNewSettings:
    def test_a_new_lookup_url_builds_a_new_service(self, make) -> None:
        controller, _hints = make("fox")
        before = controller._service

        controller.update(Config(lookup_url="http://127.0.0.1:9"), None)
        same_url = controller._service
        controller.update(Config(lookup_url="http://127.0.0.1:10"), None)

        assert same_url is before
        assert controller._service is not before

    def test_a_new_lookup_url_asks_the_new_omnia_for_its_switches(
        self, make, monkeypatch
    ) -> None:
        from omnia_desktop_clipper.lookup import LookupService
        from omnia_desktop_clipper.lookup.features import ClipperFeatures

        controller, _hints = make("fox")
        before = controller._service
        asked: list = []
        monkeypatch.setattr(LookupService, "refresh_features", lambda s: asked.append(s))
        heard: list = []
        controller.features.connect(heard.append)

        controller.update(Config(lookup_url="http://127.0.0.1:9"), None)
        assert asked == []  # the same omnia: nothing to ask
        controller.update(Config(lookup_url="http://127.0.0.1:10"), None)

        assert asked == [controller._service]
        before.features_ready.emit(ClipperFeatures(lookup=False))  # the old omnia, late
        assert heard == []


class TestTranslating:
    @staticmethod
    def _recorded(controller, monkeypatch) -> list:
        asked: list = []
        monkeypatch.setattr(
            controller._service, "translate", lambda *args: asked.append(args)
        )
        return asked

    def test_it_asks_in_the_language_from_settings(self, make, monkeypatch) -> None:
        controller, _hints = make("Hello")
        controller.update(
            Config(lookup_url="http://127.0.0.1:9", translate_into="Korean"), None
        )
        asked = self._recorded(controller, monkeypatch)

        controller.open_translate()

        assert controller._translation_panel.isVisible()
        ticket = controller._translation_panel.ticket()
        assert asked == [("Hello", "Korean", False, ticket)]

    def test_the_panels_picker_asks_without_changing_the_setting(
        self, make, monkeypatch
    ) -> None:
        controller, _hints = make("Hello")
        asked = self._recorded(controller, monkeypatch)
        controller.open_translate()

        controller._translation_panel._switch("French")

        ticket = controller._translation_panel.ticket()
        assert asked[-1] == ("Hello", "French", False, ticket)
        assert controller._config.translate_into == "Vietnamese"

    def test_the_services_answers_reach_the_panel(self, make, monkeypatch) -> None:
        from omnia_desktop_clipper.lookup.translation import Translation

        controller, _hints = make("Hello")
        self._recorded(controller, monkeypatch)
        controller.open_translate()
        panel = controller._translation_panel

        controller._service.translate_failed.emit("Hello", "No.", panel.ticket())
        assert panel._state.error == "No."
        answer = Translation("Xin chào")
        controller._service.translated.emit("Hello", answer, panel.ticket())

        assert panel._state.translation == answer

    def test_only_one_panel_is_open(self, make, monkeypatch) -> None:
        controller, _hints = make("Hello")
        self._recorded(controller, monkeypatch)
        monkeypatch.setattr(controller._service, "check", lambda *_args: None)
        controller.open_check()

        controller.open_translate()
        assert not controller._correction_panel.isVisible()

        controller.open_check()
        assert not controller._translation_panel.isVisible()

    def test_a_new_selection_dismisses_it(self, make, monkeypatch) -> None:
        controller, _hints = make("Hello")
        self._recorded(controller, monkeypatch)
        controller.open_translate()

        controller.dismiss()

        assert not controller._translation_panel.isVisible()

    def test_with_no_selection_nothing_opens(self, make) -> None:
        controller, _hints = make("")

        controller.open_translate()

        assert not controller._translation_panel.isVisible()
