"""``ClipperApp``: builds every component from the config, wires them together, applies Settings.

The work is done by the parts it wires:

* :class:`~.trigger_bridge.TriggerBridge` — the global hotkeys and the select-gesture mouse
  hook, delivered on the Qt main thread;
* :class:`~.capture_controller.CaptureController` — every capture path, ending in the one gate
  that decides whether the confirm popup is shown;
* :class:`~.lookup_controller.LookupController` — the lookup, correction and translation
  panels and the service that answers them;
* :class:`~.mac_accessibility.MacAccessibility` — the macOS Accessibility grant and AX warm-up.

What stays here is what spans them: the config and the AnkiConnect client they share, the tray,
the action pill a gesture shows, and Settings.
"""

from __future__ import annotations

import sys

from PyQt6.QtCore import QObject
from PyQt6.QtWidgets import QApplication, QDialog

from ..anki import AnkiConnectClient
from ..capture.clipboard import ClipboardCapture
from ..capture.context import ContextProvider
from ..capture.ocr import RapidOcrEngine, RegionOcrCapture
from ..platform import Desktop
from ..settings import Config, ConfigFile
from ..ui import ClipperTray, SettingsDialog
from ..ui.overlay import ActionOverlay, grab_region
from ..ui.style import plus_icon
from ..ui.tray import TOAST_TITLE
from .capture_controller import CaptureController
from .lookup_controller import LookupController
from .mac_accessibility import MacAccessibility
from .trigger_bridge import TriggerBridge


class ClipperApp(QObject):
    """The application: owns the config and the wired components."""

    def __init__(self, app: QApplication) -> None:
        """Build and wire every component from the loaded config.

        Args:
            app: The running ``QApplication``.
        """
        super().__init__()
        self._app = app
        # Dock / window icon matches the tray + web clipper.
        self._app.setWindowIcon(plus_icon())
        self._desktop = Desktop.for_platform()
        self._config_file = ConfigFile()
        self._config: Config = self._config_file.load()
        self._client = self._build_client()
        self._tray = ClipperTray(
            icon=plus_icon(),
            enabled=self._config.enabled,
            on_toggle_enabled=self._on_toggle_enabled,
            on_capture=self.capture_and_add,
            on_ocr=self.capture_ocr_and_add,
            on_settings=self.open_settings,
            on_quit=self._app.quit,
        )
        self._capture = CaptureController(
            config=self._config,
            client=self._client,
            notify=self._tray.show_message,
            desktop=self._desktop,
            capture=ClipboardCapture.for_desktop(
                use_command_key=sys.platform == "darwin"
            ),
            context=ContextProvider.for_platform(),
            ocr=RegionOcrCapture(RapidOcrEngine(), grab_region),
        )
        self._triggers = TriggerBridge(
            hotkey=self._config.hotkey,
            ocr_hotkey=self._config.ocr_hotkey,
            on_capture=self.capture_and_add,
            on_ocr=self.capture_ocr_and_add,
            on_gesture=self._show_plus,
            parent=self,
        )
        self._lookup = LookupController(
            config=self._config,
            client=self._client,
            notify=self._tray.show_message,
            capture=self._capture,
            parent=self,
        )
        # Floating "+": a global mouse hook detects a select gesture; we capture the selection
        # THEN (source app still focused) and show the "+"; clicking it adds the captured note.
        # Always wire the lookup callback and let the config decide visibility, so Settings can
        # toggle the magnifier without rebuilding the overlay.
        self._plus_overlay = ActionOverlay(
            self._capture.add_pending,
            on_lookup=self._lookup.open_lookup,
            on_check=self._lookup.open_check,
            on_translate=self._lookup.open_translate,
        )
        self._plus_overlay.set_lookup_enabled(self._config.lookup_enabled)
        self._lookup.hint.connect(self._plus_overlay.set_lookup_hint)
        # Omnia's Clippers page decides which of the pill's buttons show.
        self._lookup.features.connect(self._plus_overlay.set_features)
        self._accessibility = MacAccessibility(self._desktop, self)
        self._app.aboutToQuit.connect(self._shutdown)

    def start(self) -> None:
        """Show the tray icon and start the listeners the current config calls for."""
        self._accessibility.prepare()  # MUST precede any pynput listener
        self._tray.show()
        self._accessibility.start()  # keep the frontmost app's AX tree ready for context capture
        self._sync_listeners()

    def capture_and_add(self) -> None:
        """Capture the selection, resolve its context, confirm, and add the note."""
        self._capture.capture_and_add()

    def capture_ocr_and_add(self) -> None:
        """Drag-select a screen region, OCR it, confirm, and add the note."""
        self._capture.capture_ocr_and_add()

    def open_settings(self) -> None:
        """Open the settings dialog (with live AnkiConnect pickers) and apply changes."""
        dialog = SettingsDialog(self._config, client=self._client)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        new_config = dialog.result_config()
        self._config_file.save(new_config)
        self._apply_config(new_config)

    def _sync_listeners(self) -> None:
        """Keep the hotkeys running; start/stop the "+" mouse hook per config (and hide the pill)."""
        listen = self._config.enabled and self._config.plus_overlay
        self._triggers.sync(listen_for_gestures=listen)
        if not listen:
            self._plus_overlay.dismiss()

    def _show_plus(self, x: int, y: int) -> None:
        """A select gesture at ``(x, y)``: capture it, then show the "+" there (Qt main thread)."""
        word = self._capture.capture_at(x, y)
        if word is None:
            return
        # A new selection makes any panel on screen stale — hide them before showing the pill.
        self._lookup.dismiss()
        # The pill shows what omnia last said; a fresher answer updates it where it stands.
        self._lookup.refresh_features()
        self._plus_overlay.set_lookup_hint(
            None, word
        )  # neutral until the probe answers
        self._plus_overlay.show_at(x, y)
        if self._config.lookup_enabled:
            self._lookup.probe(word)

    def _apply_config(self, new_config: Config) -> None:
        """Adopt ``new_config``, rebuilding the client/hotkeys when they change."""
        client_changed = (
            new_config.ankiconnect_url != self._config.ankiconnect_url
            or new_config.api_key != self._config.api_key
        )
        hotkey_changed = (
            new_config.hotkey != self._config.hotkey
            or new_config.ocr_hotkey != self._config.ocr_hotkey
        )
        self._config = new_config
        if client_changed:
            self._client = self._build_client()
        self._capture.update(new_config, self._client)
        self._lookup.update(new_config, self._client)
        self._plus_overlay.set_lookup_enabled(new_config.lookup_enabled)
        # NB: we do NOT restart the keyboard hotkey listeners here — that would SIGTRAP (see
        # TriggerBridge.sync). A changed hotkey string is saved and applies on the next launch.
        self._sync_listeners()
        # Keep the tray checkbox in sync with Settings.
        self._tray.set_enabled(new_config.enabled)
        if hotkey_changed:
            self._tray.show_message(
                TOAST_TITLE, "Hotkey change saved — reopen the app to apply it."
            )

    def _on_toggle_enabled(self, enabled: bool) -> None:
        """Tray "Enabled" quick-toggle: persist the master switch and start/stop the input hooks."""
        if enabled == self._config.enabled:
            return
        self._config.enabled = enabled
        self._config_file.save(self._config)
        self._sync_listeners()

    def _shutdown(self) -> None:
        """Release the OS hotkey + mouse hooks on quit."""
        self._accessibility.stop()
        self._triggers.stop()

    def _build_client(self) -> AnkiConnectClient:
        """Construct an AnkiConnect client from the current config."""
        return AnkiConnectClient(self._config.ankiconnect_url, self._config.api_key)
