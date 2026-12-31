"""The translation panel's Qt behaviour: what it asks, what it draws, what it refuses.

Its rules are tested without a widget in ``tests/lookup/translation/test_translation_state.py``.
Skipped where ``QtWidgets`` cannot load (a headless Linux runner).
"""

from __future__ import annotations

import pytest

from conftest import requires_qt_widgets

# BEFORE the imports below: they pull in QtWidgets. Hence the E402s.
requires_qt_widgets()

from PyQt6.QtCore import QEvent, Qt  # noqa: E402
from PyQt6.QtGui import QGuiApplication  # noqa: E402
from PyQt6.QtWidgets import (  # noqa: E402
    QApplication,
    QLabel,
    QPlainTextEdit,
    QPushButton,
)

from omnia_desktop_clipper.lookup.translation import (  # noqa: E402
    TARGET_LANGUAGES,
    Translation,
)
from omnia_desktop_clipper.ui.translation_panel import TranslationPanel  # noqa: E402
from omnia_desktop_clipper.ui.translation_panel.language_picker import (  # noqa: E402
    LanguagePicker,
)

_AT = (10, 10)


@pytest.fixture
def panel(qapp):
    asked: list[tuple] = []
    widget = TranslationPanel(on_translate=lambda *args: asked.append(args))
    widget.asked = asked  # type: ignore[attr-defined]
    yield widget
    widget.hide()
    widget.deleteLater()


def _said(panel) -> str:
    return " ".join(label.text() for label in panel.findChildren(QLabel))


def _button(panel, text):
    found = [b for b in panel.findChildren(QPushButton) if b.text() == text]
    return found[0] if found else None


def _view(panel) -> QPlainTextEdit:
    return panel.findChild(QPlainTextEdit)


def _picker(panel) -> LanguagePicker:
    return panel.findChild(LanguagePicker)


def _pick(panel, language) -> None:
    for action in _picker(panel).menu_of_languages.actions():
        if action.text() == language:
            action.trigger()
            return
    raise AssertionError(f"{language} is not in the menu")


class TestWhatItDraws:
    def test_it_waits_in_the_language_asked_for(self, panel):
        panel.start("Hello.", _AT, "Korean")

        assert panel.isVisible()
        assert "Translating…" in _said(panel)
        assert "Korean" in _picker(panel).text()
        assert panel._copy_button is None

    def test_the_answer_and_its_source_language(self, panel):
        ticket = panel.start("Hello.\nBye.", _AT, "Vietnamese")

        panel.apply_translation(ticket, Translation("Xin chào.\nTạm biệt.", "English"))

        assert _view(panel).toPlainText() == "Xin chào.\nTạm biệt."
        assert "English" in _said(panel)

    def test_an_unknown_source_language_is_not_mentioned(self, panel):
        ticket = panel.start("Hello.", _AT, "Vietnamese")

        panel.apply_translation(ticket, Translation("Xin chào."))

        assert "→" not in _said(panel)

    def test_markup_is_shown_as_text(self, panel):
        ticket = panel.start("x", _AT, "French")
        panel.apply_translation(ticket, Translation("<b>gras</b> &amp;", "<i>x</i>"))

        assert _view(panel).toPlainText() == "<b>gras</b> &amp;"

        panel.report_failure(ticket, "<b>no</b>")

        said = [w for w in panel.findChildren(QLabel) if w.text() == "<b>no</b>"]
        assert [w.textFormat() for w in said] == [Qt.TextFormat.PlainText]

    def test_a_short_answer_does_not_scroll_and_a_long_one_does(self, panel, qapp):
        ticket = panel.start("x", _AT, "French")
        panel.apply_translation(ticket, Translation("Une phrase courte. " * 8))
        qapp.processEvents()
        assert _view(panel).verticalScrollBar().maximum() == 0

        ticket = panel.start("x", _AT, "French")
        panel.apply_translation(ticket, Translation("Une longue phrase. " * 300))
        qapp.processEvents()

        assert _view(panel).verticalScrollBar().maximum() > 0
        assert panel.height() <= 560
        copy = panel._copy_button
        bottom = copy.mapTo(panel, copy.rect().bottomLeft()).y()
        assert bottom < panel.height(), "Copy was pushed off the panel"


class TestPickingAnotherLanguage:
    def test_the_menu_offers_the_thirteen_with_the_current_one_ticked(self, panel):
        panel.start("Hello.", _AT, "Thai")

        actions = _picker(panel).menu_of_languages.actions()

        assert [a.text() for a in actions] == list(TARGET_LANGUAGES)
        assert [a.text() for a in actions if a.isChecked()] == ["Thai"]

    def test_a_language_set_by_hand_is_shown_and_offered(self, panel):
        panel.start("Hello.", _AT, "Swahili")

        assert "Swahili" in _picker(panel).text()
        assert _picker(panel).menu_of_languages.actions()[0].text() == "Swahili"

    def test_it_asks_again_at_once_for_the_same_text(self, panel):
        ticket = panel.start("Hello.", _AT, "Vietnamese")
        panel.apply_translation(ticket, Translation("Xin chào.", "English"))

        _pick(panel, "French")

        assert panel.asked == [("Hello.", "French")]
        assert "Translating…" in _said(panel)
        assert "French" in _picker(panel).text()

    def test_the_answer_in_the_earlier_language_loses(self, panel):
        slow = panel.start("Hello.", _AT, "Vietnamese")
        _pick(panel, "French")
        panel.apply_translation(panel.ticket(), Translation("Bonjour."))

        panel.apply_translation(slow, Translation("Xin chào."))
        panel.report_failure(slow, "Too late.")

        assert _view(panel).toPlainText() == "Bonjour."

    def test_the_language_on_screen_asks_nothing(self, panel):
        panel.start("Hello.", _AT, "Vietnamese")

        _pick(panel, "Vietnamese")

        assert panel.asked == []

    def test_the_panel_stays_while_its_own_menu_is_open(self, panel, qapp):
        # The menu takes the activation on some platforms, and losing it is what dismisses a
        # panel: without the exception the picker would close the panel it belongs to.
        panel.start("Hello.", _AT, "Vietnamese")
        _picker(panel).click()
        assert QApplication.activePopupWidget() is _picker(panel).menu_of_languages

        QApplication.sendEvent(panel, QEvent(QEvent.Type.WindowDeactivate))
        assert panel.isVisible()

        _picker(panel).menu_of_languages.close()
        QApplication.sendEvent(panel, QEvent(QEvent.Type.WindowDeactivate))
        assert not panel.isVisible()

    def test_drawing_the_panel_does_not_open_the_menu(self, panel):
        panel.start("Hello.", _AT, "Vietnamese")

        assert not _picker(panel).menu_of_languages.isVisible()


class TestAFailure:
    def test_it_says_why_and_offers_to_try_again(self, panel):
        ticket = panel.start("Hello.", _AT, "French")

        panel.report_failure(ticket, "Translate is off in Omnia.")
        assert "Translate is off in Omnia." in _said(panel)
        _button(panel, "Try again").click()

        assert panel.asked == [("Hello.", "French")]
        assert "Translating…" in _said(panel)


class TestADismissedPanel:
    def test_an_answer_does_not_reopen_it(self, panel):
        ticket = panel.start("Hello.", _AT, "French")
        panel.hide()

        panel.apply_translation(ticket, Translation("Bonjour."))
        panel.report_failure(ticket, "Too late.")

        assert not panel.isVisible()


class TestCopy:
    def test_it_copies_the_translation_and_says_so(self, panel):
        ticket = panel.start("Hello.", _AT, "French")
        panel.apply_translation(ticket, Translation("Bonjour.\nAu revoir."))
        button = _button(panel, "Copy")

        button.click()

        assert QGuiApplication.clipboard().text() == "Bonjour.\nAu revoir."
        assert button.text() == "Copied"
        panel._restore_copy(button)
        assert button.text() == "Copy"
