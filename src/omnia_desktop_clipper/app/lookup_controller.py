"""The lookup, correction and translation panels, and the service that answers them.

The magnifier opens the lookup panel ("is this word in my collection?"), the wand opens the
correction panel ("what is wrong with this phrase?"), the translate button the translation panel
("what does this say in my language?"). All ask omnia's loopback service, off the main thread,
through one :class:`~omnia_desktop_clipper.lookup.LookupService`, whose answers arrive as queued
signals and are routed here to whichever panel asked.
"""

from __future__ import annotations

import threading
from typing import Optional

from PyQt6.QtCore import QObject, pyqtSignal

from ..anki import AnkiConnectClient
from ..lookup import LookupService
from ..lookup.features import ClipperFeatures, FeaturesClient
from ..lookup.phrase_check import CheckClient
from ..lookup.regeneration import GenerateClient
from ..lookup.search import LookupClient
from ..lookup.translation import TranslateClient
from ..settings import Config
from ..ui.correction_panel import CorrectionPanel
from ..ui.lookup_panel import LookupPanel
from ..ui.translation_panel import TranslationPanel
from ..ui.tray import TOAST_TITLE
from .capture_controller import CaptureController, Notify


class LookupController(QObject):
    """Opens the panels for the pending selection and routes the service's answers into them."""

    #: ``(count or None, word)`` — what the magnifier should say before it is clicked.
    hint = pyqtSignal(object, str)
    #: ``ClipperFeatures`` — which buttons omnia's Clippers page shows for this app.
    features = pyqtSignal(object)
    # Fetched media bytes coming back from a worker thread; the queued connection delivers them
    # to the panel's callback on the Qt main thread (QPixmap is main-thread-only).
    _media_ready = pyqtSignal(object, object)

    def __init__(
        self,
        *,
        config: Config,
        client: AnkiConnectClient,
        notify: Notify,
        capture: CaptureController,
        parent: Optional[QObject] = None,
    ) -> None:
        """Build the service and the panels.

        Args:
            config: The current settings (replaced through :meth:`update`).
            client: AnkiConnect, for the media fallback and "Open in Anki".
            notify: Shows a toast.
            capture: Holds the selection the panels are about, and adds it.
            parent: The owning QObject (it must live on the main thread).
        """
        super().__init__(parent)
        self._config = config
        self._client = client
        self._notify = notify
        self._capture = capture
        # Lookup: omnia's add-on plugin does the searching/triage; this app renders the answer.
        self._service = self._build_service()
        self._lookup_panel = LookupPanel(
            on_add=capture.add_pending,
            on_open_in_anki=self._open_in_anki,
            request_media=self._request_media,
            on_generate=self._request_generate,
        )
        # Its own panel, not a mode of the lookup one: they answer different questions about the
        # same selection, and a glance has to be enough to tell which is on screen.
        self._correction_panel = CorrectionPanel(
            on_check=self._request_check, on_save=self._request_save
        )
        self._translation_panel = TranslationPanel(on_translate=self._request_translate)
        self._media_ready.connect(lambda cb, data: cb(data))
        # Asked at start, and again with every selection (refresh_features).
        self._service.refresh_features()

    def update(self, config: Config, client: AnkiConnectClient) -> None:
        """Adopt new settings; a new lookup URL means a new service, asked for its switches at
        once (the old one's answer, if it lands late, is about another omnia: dropped)."""
        url_changed = config.lookup_url != self._config.lookup_url
        self._config = config
        self._client = client
        if url_changed:
            self._service.features_ready.disconnect(self._on_features)
            self._service = self._build_service()
            self._service.refresh_features()

    def dismiss(self) -> None:
        """A new selection makes any panel on screen stale — hide them all, abandon their requests.

        ALL the panels: a correction left up over a new selection is not stale decoration, it is a
        wrong answer to the question now on screen.

        And a check (or a translation) IN FLIGHT has to be abandoned explicitly. The only thing a new selection
        fires is :meth:`probe`, which deliberately invalidates lookups alone, so nothing else
        supersedes it — and a correction that lands afterwards does not merely draw into a
        hidden panel, it shows, raises and ACTIVATES it, stealing focus from whatever the user
        has since started typing in.
        """
        self._lookup_panel.hide()
        self._correction_panel.hide()
        self._translation_panel.hide()
        self._service.cancel_check()
        self._service.cancel_translation()

    def refresh_features(self) -> None:
        """Ask omnia again which buttons to show (a selection is about to show the pill).

        As cheap as the probe that comes with it, and it is why a switch flipped in Anki is
        obeyed from the next selection on, without restarting this app.
        """
        self._service.refresh_features()

    def probe(self, word: str) -> None:
        """Cheap existence probe so the magnifier can say "N cards" / "no card yet" BEFORE it is
        clicked. Runs off the Qt thread; a failure just leaves the neutral look."""
        self._service.probe(word)

    def open_lookup(self) -> None:
        """The magnifier was clicked: open the panel (loading) and run the full lookup."""
        word = self._capture.pending_word
        if not word:
            return
        # Opening one popover closes the others.
        self._correction_panel.hide()
        self._translation_panel.hide()
        self._lookup_panel.show_loading(word, self._capture.gesture_pos)
        self._service.lookup(word)

    def open_check(self) -> None:
        """The wand was clicked: open the correction panel (waiting) and run the check."""
        phrase = self._capture.pending_word
        if not phrase:
            return
        # The other panels answer different questions about the same selection; two popovers
        # stacked at the cursor is not a layout anybody meant.
        self._lookup_panel.hide()
        self._translation_panel.hide()
        ticket = self._correction_panel.start(phrase, self._capture.gesture_pos)
        self._service.check(phrase, "", False, ticket)

    def open_translate(self) -> None:
        """The translate button was clicked: open its panel (waiting) in Settings' language."""
        text = self._capture.pending_word
        if not text:
            return
        self._lookup_panel.hide()
        self._correction_panel.hide()
        target = self._config.translate_into
        ticket = self._translation_panel.start(text, self._capture.gesture_pos, target)
        self._service.translate(text, target, False, ticket)

    # -- requests from the panels --------------------------------------------------------

    def _request_check(self, phrase: str, mode: str, refresh: bool) -> None:
        """The panel's register toggle: check the same phrase as the other register.

        The panel has already started its own request and holds the ticket; this only has to
        carry it to the service, which echoes it back with the answer.
        """
        self._service.check(phrase, mode, refresh, self._correction_panel.ticket())

    def _request_translate(self, text: str, target: str) -> None:
        """The panel's language picker, or its "Try again": translate the same text again."""
        self._service.translate(text, target, False, self._translation_panel.ticket())

    def _request_save(self, phrase: str, mode: str) -> None:
        """The panel's Save button: keep this correction as a note, off the UI thread.

        The ticket goes with it so a late answer can be matched against what is on screen. The
        NOTE is written either way — that guard decides whether anyone is told, not whether the
        work happens.
        """
        self._service.save(phrase, mode, self._correction_panel.ticket())

    def _request_generate(self, note_id: int, fields: list[str] | None) -> None:
        """Ask omnia to regenerate a note's fields (``None`` = all of them), off the UI thread.

        The answer takes tens of seconds — it calls an LLM/TTS provider — so it comes back
        through the service's signals rather than a return value, and lands in the panel that
        is still open (:meth:`LookupPanel.apply_generation`).
        """
        self._service.generate(note_id, fields)

    def _request_media(self, filename: str, on_ready) -> None:
        """Fetch a media file off the UI thread and hand the bytes back on it.

        The lookup panel needs the bytes to build a QPixmap, which is main-thread-only, so the
        HTTP round-trip runs on a throwaway thread and the result returns through a queued
        signal. A failure delivers ``None``, which the panel renders as "Image unavailable".

        OMNIA FIRST, AnkiConnect second. This used to go straight to AnkiConnect, which is a
        separate add-on the user may simply not have installed -- and then every image in the
        panel read "Image unavailable" while the panel itself worked perfectly, because the
        panel comes from omnia's own service and the image did not. Omnia serves the file now;
        AnkiConnect stays as the fallback for an older omnia that has no /media route.
        """

        def work() -> None:
            data = None
            try:
                data = self._service.media(filename)
            except Exception:
                data = None
            if data is None:
                try:
                    data = self._client.retrieve_media_file(filename)
                except Exception:
                    data = None
            self._media_ready.emit(on_ready, data)

        threading.Thread(target=work, name="omnia-media", daemon=True).start()

    def _open_in_anki(self, note_id: int) -> None:
        """Reveal the note in Anki's browser (best-effort; a failure just toasts)."""
        try:
            self._client.gui_browse(f"nid:{note_id}")
        except Exception as exc:
            self._notify(TOAST_TITLE, f"Could not open Anki: {exc}")

    # -- answers from the service --------------------------------------------------------

    def _on_lookup_probed(self, word: str, count: int) -> None:
        """Reflect the probe on the magnifier (count badge, or a muted "no card yet")."""
        if self._capture.pending_word != word:
            return  # the user moved on; don't relabel a pill for a different word
        self.hint.emit(None if count < 0 else count, word)

    def _on_features(self, features: ClipperFeatures) -> None:
        """Omnia said which buttons to show: the panel's offers here, the pill's via the app."""
        self._lookup_panel.set_offers(
            add_note=features.add_note, regenerate=features.regenerate
        )
        self.features.emit(features)

    def _on_lookup_finished(self, word: str, view: object) -> None:
        self._lookup_panel.show_result(view, self._capture.gesture_pos)

    def _on_lookup_failed(self, word: str, message: str) -> None:
        self._lookup_panel.show_error(word, message, self._capture.gesture_pos)

    def _on_generate_finished(self, note_id: int, outcome: object) -> None:
        self._lookup_panel.apply_generation(note_id, outcome)

    def _on_generate_failed(
        self, note_id: int, message: str, names: object = ()
    ) -> None:
        self._lookup_panel.report_generation_failure(
            note_id, message, tuple(names or ())
        )

    def _on_check_finished(self, phrase: str, correction: object, ticket: int) -> None:
        self._correction_panel.apply_correction(ticket, correction)

    def _on_check_failed(self, phrase: str, message: str, ticket: int) -> None:
        self._correction_panel.report_failure(ticket, message)

    def _on_translate_finished(
        self, text: str, translation: object, ticket: int
    ) -> None:
        self._translation_panel.apply_translation(ticket, translation)

    def _on_translate_failed(self, text: str, message: str, ticket: int) -> None:
        self._translation_panel.report_failure(ticket, message)

    def _on_save_finished(self, phrase: str, summary: str, ticket: int) -> None:
        self._correction_panel.report_saved(ticket, summary)

    def _on_save_failed(self, phrase: str, message: str, ticket: int) -> None:
        self._correction_panel.report_save_failed(ticket, message)

    def _build_service(self) -> LookupService:
        """Construct the lookup service for the configured URL and wire its signals."""
        service = LookupService(
            LookupClient(self._config.lookup_url),
            GenerateClient(self._config.lookup_url),
            CheckClient(self._config.lookup_url),
            FeaturesClient(self._config.lookup_url),
            TranslateClient(self._config.lookup_url),
        )
        service.features_ready.connect(self._on_features)
        service.checked.connect(self._on_check_finished)
        service.check_failed.connect(self._on_check_failed)
        service.translated.connect(self._on_translate_finished)
        service.translate_failed.connect(self._on_translate_failed)
        service.saved.connect(self._on_save_finished)
        service.save_failed.connect(self._on_save_failed)
        service.finished.connect(self._on_lookup_finished)
        service.failed.connect(self._on_lookup_failed)
        service.probed.connect(self._on_lookup_probed)
        service.generated.connect(self._on_generate_finished)
        service.generate_failed.connect(self._on_generate_failed)
        return service
