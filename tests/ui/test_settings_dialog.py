"""Tests for the settings dialog's "Translate into" picker.

Skipped where ``QtWidgets`` cannot load.
"""

from __future__ import annotations

from conftest import requires_qt_widgets

# BEFORE the imports below: they pull in QtWidgets. Hence the E402s.
requires_qt_widgets()

from omnia_desktop_clipper.lookup.translation import TARGET_LANGUAGES  # noqa: E402
from omnia_desktop_clipper.settings import Config  # noqa: E402
from omnia_desktop_clipper.ui import SettingsDialog  # noqa: E402


def _offered(dialog) -> list[str]:
    combo = dialog._translate_combo
    return [combo.itemText(i) for i in range(combo.count())]


class TestTranslateInto:
    def test_it_offers_the_thirteen_starting_at_vietnamese(self, qapp):
        dialog = SettingsDialog(Config())

        assert _offered(dialog) == list(TARGET_LANGUAGES)
        assert dialog._translate_combo.currentText() == "Vietnamese"

    def test_the_choice_is_saved(self, qapp):
        dialog = SettingsDialog(Config())

        dialog._translate_combo.setCurrentText("Japanese")

        assert dialog.result_config().translate_into == "Japanese"

    def test_a_stored_language_that_is_not_listed_is_shown_and_kept(self, qapp):
        dialog = SettingsDialog(Config(translate_into="Swahili"))

        assert dialog._translate_combo.currentText() == "Swahili"
        assert dialog.result_config().translate_into == "Swahili"
        assert _offered(dialog) == ["Swahili", *TARGET_LANGUAGES]
