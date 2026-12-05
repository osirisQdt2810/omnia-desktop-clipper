"""Turning a selection into an Anki note — every capture path, ending in one gate.

Three paths, all ending in the same confirm-popup -> AnkiConnect add:

* the capture hotkey / tray "Capture now" -> clipboard selection -> context sentence
  (via the OS accessibility provider, falling back to the selection);
* the OCR hotkey / tray "Capture text from screen" -> drag a screen region -> RapidOCR text;
* a select gesture -> the selection captured THEN (source app still focused) -> held until the
  "+" is clicked (or the lookup panel's "Add to Anki").

Whether the popup is shown is decided by :class:`~.capture_action.CaptureAction`, which is
Qt-free and tested; :meth:`CaptureController._confirm_and_add` is the one place that obeys it.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Optional

from PyQt6.QtWidgets import QDialog

from ..anki import AnkiConnectClient, AnkiConnectError
from ..capture import SelectionCapture
from ..capture.context import ContextProvider
from ..capture.ocr import RegionOcrCapture
from ..platform import Desktop
from ..settings import Config
from ..ui import CapturePopup
from ..ui.overlay import RegionSelectOverlay
from ..ui.tray import TOAST_TITLE
from .capture_action import CaptureAction

_MAX_TOAST_WORD = 40

#: ``(title, message)`` — a transient notification (the tray's toast).
Notify = Callable[[str, str], None]


class CaptureController:
    """Captures the selection (hotkey, OCR region, gesture) and adds it to Anki."""

    def __init__(
        self,
        *,
        config: Config,
        client: AnkiConnectClient,
        notify: Notify,
        desktop: Desktop,
        capture: SelectionCapture,
        context: ContextProvider,
        ocr: RegionOcrCapture,
    ) -> None:
        """Initialise the controller.

        Args:
            config: The current settings (replaced through :meth:`update`).
            client: Adds the note (replaced through :meth:`update`).
            notify: Shows a toast.
            desktop: Answers which app is in front and where the cursor is.
            capture: Takes the current selection.
            context: Finds the sentence around a selection.
            ocr: Reads text off a screen region.
        """
        self._config = config
        self._client = client
        self._notify = notify
        self._desktop = desktop
        self._capture = capture
        self._context = context
        self._ocr = ocr
        # The (word, context) captured at gesture time, consumed when the "+" is clicked.
        self._pending: tuple[str, str] | None = None
        # Where the "+" was shown, so a panel opens next to the word you were reading.
        self._gesture_pos: tuple[int, int] = (0, 0)

    def update(self, config: Config, client: AnkiConnectClient) -> None:
        """Adopt new settings and the client built for them."""
        self._config = config
        self._client = client

    @property
    def pending_word(self) -> str:
        """The word captured at the last gesture, or ``""`` once it has been consumed."""
        return self._pending[0] if self._pending else ""

    @property
    def gesture_pos(self) -> tuple[int, int]:
        """Where the last gesture happened."""
        return self._gesture_pos

    def _is_busy(self) -> bool:
        """Whether a capture is mid-flight, so this request must be dropped.

        The settle inside a capture PUMPS the event loop, and a pump delivers the queued
        cross-thread signals every gesture and hotkey in this app arrives on. Anything that
        opens a modal -- the confirm popup, the OCR region overlay -- would then run its own
        event loop UNDERNEATH the outer capture's ``finally``, which is still holding the
        user's real clipboard waiting to put it back. The user can sit in that modal copying
        whatever they like, and the outer ``restore`` would then overwrite it.

        Dropping is right rather than queueing: the request was made against a selection the
        outer capture is already in the middle of taking.
        """
        return self._capture.in_flight

    def capture_and_add(self) -> None:
        """Capture the selection, resolve its context, confirm, and add the note."""
        if (
            not self._config.enabled
        ):  # master switch off (also covers the tray "Capture now")
            return
        if self._is_busy():
            # Every other exit from this method toasts, and this one is the least obvious of
            # them: the user pressed a hotkey and would otherwise get silence.
            self._notify(TOAST_TITLE, "Already capturing — try again in a moment.")
            return
        try:
            selection = self._capture.capture()
        except (
            Exception
        ) as exc:  # capture must never crash the app (mirror the OCR path)
            # Synthesising the copy keystroke can raise without Accessibility/Input-Monitoring
            # permission (macOS) or under Wayland — toast instead of dying in the queued slot.
            self._notify(
                f"{TOAST_TITLE} — capture failed",
                f"Couldn't capture the selection ({exc}). Check accessibility/input permissions.",
            )
            return
        if not selection:
            self._notify(TOAST_TITLE, "Nothing was selected to capture.")
            return
        word = selection.strip()
        # The context provider returns the enclosing sentence (macOS Accessibility) or, on
        # any other platform / failure, the selection itself.
        context = self._context.resolve(selection)
        self._confirm_and_add(word, context)

    def capture_ocr_and_add(self) -> None:
        """Drag-select a screen region, OCR it, confirm, and add the note."""
        if (
            not self._config.enabled
        ):  # master switch off (also covers the tray OCR item)
            return
        if self._is_busy():
            # The region overlay runs its own event loop; it must not nest inside a capture.
            return
        region = RegionSelectOverlay().select_region()
        if region is None:
            return
        try:
            text = self._ocr.capture(region)
        except Exception as exc:  # OCR must never crash the app
            self._notify(f"{TOAST_TITLE} — OCR failed", str(exc))
            return
        if not text:
            self._notify(TOAST_TITLE, "No text found in the selected region.")
            return
        # First line is the likely target word; the whole recognised block is the context.
        word = text.splitlines()[0].strip() or text.strip()
        self._confirm_and_add(word, text.strip())

    def capture_at(self, x: int, y: int) -> Optional[str]:
        """Capture the selection NOW, for a gesture at ``(x, y)``; return its word, or ``None``.

        Capturing here — at gesture time, while the SOURCE app is still focused and the text is
        still selected — is essential: clicking the "+" activates our app and the source app
        loses its selection, so a copy taken at click time grabs nothing (the note never adds).
        As a bonus this makes the "+" appear only when text is actually selected, not on every
        double-click. The capture runs on the Qt main thread (``QtClipboard`` is main-thread-only),
        which only delays the "+" by the copy's settle time; the source app (a separate process)
        is not blocked.

        The capture is held as the pending one until :meth:`add_pending` consumes it.
        """
        if not self._config.enabled:  # master switch off
            return None
        if self._is_busy():
            return None  # a second gesture landed inside the first capture's settle
        if self._config.skip_in_browsers and self._desktop.browser_in_front():
            # The web clipper owns browsers: it reads the DOM, so it gets the exact sentence AND
            # the whole paragraph plus the page URL — more than accessibility can give here — and
            # showing both would put two "+" buttons on screen.
            return None
        try:
            selection = self._capture.capture()
        except (
            Exception
        ):  # capture backend / permission error: best-effort, show nothing
            return None
        if not selection:
            return None  # nothing selected -> no "+"
        word = selection.strip()
        # Hand the gesture point to the resolver: the element under it is the paragraph the user
        # was reading, which identifies WHICH occurrence of a repeated word they meant.
        context = self._context.resolve(selection, position=(x, y))
        self._pending = (word, context)
        self._gesture_pos = (x, y)
        return word

    def add_pending(self) -> None:
        """Confirm + add the capture taken at gesture time (the "+", or the panel's "Add")."""
        pending = self._pending
        self._pending = None
        if pending is not None:
            self._confirm_and_add(*pending)

    def _confirm_and_add(self, word: str, context: str) -> None:
        """Add the capture, showing the confirm popup first unless ``auto_add`` is on.

        Every capture path and the lookup panel's "Add to Anki" end here, so the setting
        governs all of them — which is the point: every one of them starts with a deliberate
        gesture, so re-asking is the thing being switched off, not a particular button.

        The rule itself lives in :class:`~omnia_desktop_clipper.app.capture_action.CaptureAction`,
        which is Qt-free and therefore testable; this method only obeys it. Note the two
        emptiness checks are NOT the same check: ``decide`` guards the capture as grabbed,
        and the one below guards what the user left in the popup after editing.
        """
        action = CaptureAction.decide(
            auto_add=self._config.auto_add, word=word, context=context
        )
        if action is CaptureAction.DROP:
            return
        if action is CaptureAction.ADD:
            self._add_note(word, context)
            return
        popup = CapturePopup(
            word=word,
            context=context,
            deck=self._config.deck_name,
            model=self._config.model_name,
            position=self._cursor_pos(),
        )
        if popup.exec() != QDialog.DialogCode.Accepted:
            return
        edited_word, edited_context = popup.word(), popup.context()
        if not edited_word and not edited_context:
            return
        self._add_note(edited_word, edited_context)

    def _add_note(self, word: str, context: str) -> None:
        """Send the note to AnkiConnect and toast success/failure."""
        try:
            self._client.add_note(
                word,
                context,
                deck=self._config.deck_name,
                model=self._config.model_name,
                field_map=self._config.field_map,
                tags=self._config.tags(),
            )
        except AnkiConnectError as exc:
            self._notify(f"{TOAST_TITLE} — failed", str(exc))
            return
        shown = word or context
        if len(shown) > _MAX_TOAST_WORD:
            shown = shown[: _MAX_TOAST_WORD - 1] + "…"
        self._notify(TOAST_TITLE, f"Added to Anki: {shown}")

    def _cursor_pos(self) -> tuple[int, int] | None:
        """Return the cursor position for popup placement (best-effort)."""
        try:
            return self._desktop.cursor_pos()
        except (RuntimeError, ImportError):
            return None
