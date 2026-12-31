"""The popover every panel is: a frameless window anchored at the cursor that fades in.

The lookup, correction and translation panels open from the same pill over the same selection and
behave identically as windows — anchored beside the word you were reading, flipped and clamped
to stay on screen, focusable and dismissed by Esc or a click elsewhere, re-rendered by swapping
in a fresh content widget. That window behaviour lives here once; each panel only draws its
content.

Design notes (the parts that are decisions, not taste):

* **Anchored, not centred.** It opens next to the cursor where you were reading, and flips /
  clamps to stay on screen, so your eye never has to travel.
* **Focusable, unlike the action pill.** You read, scroll and dismiss a popover, so it takes
  focus and Esc closes it — the opposite of the pill, which must never steal focus.
"""

from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import QEasingCurve, QEvent, QPropertyAnimation, Qt, QTimer
from PyQt6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PyQt6.QtWidgets import QApplication, QFrame, QVBoxLayout, QWidget

from ..platform import Desktop
from .style import theme

_MAX_HEIGHT = 560
_CURSOR_OFFSET = 16
_SCREEN_MARGIN = 12
_FADE_MS = 130
#: How often to look again whether a menu of the panel's own has closed.
_MENU_CHECK_MS = 120


class Popover(QWidget):
    """A frameless, focusable, cursor-anchored panel whose content is rebuilt per state."""

    def __init__(self, width: int) -> None:
        """Build the window: a fixed-width root frame holding one swappable content widget.

        Args:
            width: The panel's fixed width in pixels.
        """
        super().__init__(
            None,
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool,
        )
        self._width = width
        self._desktop = Desktop.for_platform()
        self.setFixedWidth(width)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self._root = QFrame(self)
        self._root.setObjectName("lookupRoot")
        outer.addWidget(self._root)

        # The root holds exactly ONE child: the current state's content widget. Each render
        # swaps in a brand-new widget rather than emptying a long-lived layout — a reused
        # QVBoxLayout keeps reporting the OLD size hint after its items are taken out, which
        # collapsed the panel to its margins on every state change after the first.
        self._shell = QVBoxLayout(self._root)
        self._shell.setContentsMargins(18, 16, 18, 16)
        self._shell.setSpacing(0)
        self._content: Optional[QWidget] = None
        self._body: QVBoxLayout = QVBoxLayout()

        # Esc closes — a popover takes focus, so it must be dismissable from the keyboard.
        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, activated=self.hide)

        # A short fade so the panel arrives instead of snapping into place. Kept on the WINDOW
        # opacity (not a graphics effect) because effects on a translucent frameless window
        # render badly on macOS.
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(_FADE_MS)
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)

    def event(self, event) -> bool:
        """Dismiss the panel when its window stops being the active one.

        A popover must vanish when you click away from it. ``focusOutEvent`` is not enough for a
        frameless tool window — focus can move without the widget being told — but
        ``WindowDeactivate`` fires whenever the window loses activation, including a click on
        another application or on the clipper's own tray icon, which is exactly the case that
        left a stale panel on screen.

        A menu the panel itself opened (the language picker) takes the activation too on some
        platforms. The panel stays under it, and goes away afterwards if the click that closed
        the menu landed elsewhere.
        """
        if event.type() == QEvent.Type.WindowDeactivate and self.isVisible():
            if self._own_menu_is_open():
                self._wait_for_menu()
            else:
                self.hide()
        return super().event(event)

    def _own_menu_is_open(self) -> bool:
        """Whether the popup on screen, if any, belongs to a widget of this panel."""
        widget = QApplication.activePopupWidget()
        while widget is not None and widget is not self:
            widget = widget.parentWidget()
        return widget is self

    def _wait_for_menu(self) -> None:
        """Look again once the panel's menu has had time to close and give the focus back."""
        if self._own_menu_is_open():
            QTimer.singleShot(_MENU_CHECK_MS, self._wait_for_menu)
        else:
            QTimer.singleShot(_MENU_CHECK_MS, self._hide_if_left)

    def _hide_if_left(self) -> None:
        if self.isVisible() and not self.isActiveWindow():
            self.hide()

    # -- content -------------------------------------------------------------------------

    def _clear(self) -> theme.Palette:
        """Install a fresh content widget, re-apply the appearance, and return its palette."""
        # Handles into the old content go first: it is about to be destroyed, and a handle to a
        # deleted widget is how a late answer becomes a crash.
        self._forget_content()
        if self._content is not None:
            self._shell.removeWidget(self._content)
            # setParent(None) detaches it NOW; deleteLater alone would leave a child whose
            # stale geometry keeps influencing the root's size hint.
            self._content.setParent(None)
            self._content.deleteLater()
        self._content = QWidget(self._root)
        self._body = QVBoxLayout(self._content)
        self._body.setContentsMargins(0, 0, 0, 0)
        self._body.setSpacing(10)
        self._shell.addWidget(self._content)
        colors = theme.palette()
        self.setStyleSheet(theme.stylesheet(colors))
        return colors

    def _forget_content(self) -> None:
        """Drop every handle into the content widget :meth:`_clear` is about to destroy."""

    # -- presentation --------------------------------------------------------------------

    def _present(self, position: tuple[int, int], *, fresh: bool = True) -> None:
        """Size to content, keep the panel fully on screen, show it and take focus.

        Args:
            position: Where the gesture happened; the panel anchors beside it.
            fresh: Whether this is a new appearance (fade in) rather than a re-render of an
                already-visible panel (no fade — re-fading on every redraw would flicker).
        """
        fresh = fresh and not self.isVisible()
        # Show the freshly built content BEFORE measuring. Widgets added to an already-visible
        # parent are not shown automatically, and QLayout ignores hidden children when computing
        # a size hint — which collapsed every state after the first to its margins alone.
        # self.show() cannot fix it: on an already-visible panel it is a no-op and never
        # cascades, so the new subtree is shown explicitly.
        if self._content is not None:
            for child in self._content.findChildren(QWidget):
                if (
                    not child.isWindow()
                ):  # a button's menu is a child too, and stays closed
                    child.show()
            self._content.show()
        self.show()
        # Release the previous state's pinned height: a stale fixed height clamps the new layout.
        self.setMinimumHeight(0)
        self.setMaximumHeight(_MAX_HEIGHT)
        layout = self.layout()
        if layout is not None:
            layout.activate()
        self.adjustSize()
        height = min(self.sizeHint().height(), _MAX_HEIGHT)
        self.setFixedHeight(height)
        self.move(*self._anchor(position, height))
        self.raise_()
        self._play_fade(fresh)
        self._on_geometry_settled()
        # Unlike the action pill, a popover IS meant to take focus (scroll + Esc).
        self._desktop.promote_over_all_apps(self, activate=True)
        self.activateWindow()

    def _on_geometry_settled(self) -> None:
        """Called once the panel has its final size and place, before it takes focus."""

    def _play_fade(self, fresh: bool) -> None:
        """Fade the panel in on a fresh appearance; leave it opaque on a re-render."""
        if not fresh:
            self.setWindowOpacity(1.0)
            return
        self._fade.stop()
        self.setWindowOpacity(0.0)
        self._fade.start()

    def _anchor(self, position: tuple[int, int], height: int) -> tuple[int, int]:
        """Place near ``position``, flipping/clamping so the panel stays on screen."""
        x, y = position
        x += _CURSOR_OFFSET
        y += _CURSOR_OFFSET
        screen = QGuiApplication.screenAt(self.mapToGlobal(self.rect().center()))
        if screen is None:
            screen = QGuiApplication.primaryScreen()
        if screen is None:
            return x, y
        area = screen.availableGeometry()
        if x + self._width > area.right() - _SCREEN_MARGIN:
            x = max(area.left() + _SCREEN_MARGIN, x - self._width - _CURSOR_OFFSET * 2)
        if y + height > area.bottom() - _SCREEN_MARGIN:
            y = max(
                area.top() + _SCREEN_MARGIN, area.bottom() - height - _SCREEN_MARGIN
            )
        return x, y
