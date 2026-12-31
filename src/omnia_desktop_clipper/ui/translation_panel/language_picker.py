"""The translation panel's language picker: a button naming the language, with a menu of them."""

from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtWidgets import QMenu, QPushButton

from ...lookup.translation import target_choices


class LanguagePicker(QPushButton):
    """Shows the current target language; pressing it offers the others.

    A button with a menu rather than a ``QComboBox``: a styled combo box loses its arrow and
    looks different on each platform, where this is drawn like the panel's other buttons.
    """

    def __init__(self, current: str, on_pick: Callable[[str], None]) -> None:
        """Build the picker.

        Args:
            current: The language being translated into (offered even when it is not a listed one).
            on_pick: Called with the language chosen from the menu.
        """
        super().__init__(f"{current}  ▾")
        self.setObjectName("translateAction")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Translate into another language")
        # A child of the button, so the panel knows the menu for its own popup.
        self.menu_of_languages = QMenu(self)
        self.menu_of_languages.setObjectName("languageMenu")
        for language in target_choices(current):
            action = self.menu_of_languages.addAction(language)
            action.setCheckable(True)
            action.setChecked(language == current)
            action.triggered.connect(
                lambda _checked=False, name=language: on_pick(name)
            )
        self.clicked.connect(self._open_menu)

    def _open_menu(self) -> None:
        """Open the menu under the button, without blocking (``popup``, not ``exec``)."""
        self.menu_of_languages.popup(
            self.mapToGlobal(QPoint(0, self.rect().height() + 2))
        )
