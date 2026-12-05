"""Tests for ``ClipperApp``: it builds, wires, applies new settings and shuts down cleanly.

Every part it wires is tested on its own; this is the check that the wiring itself holds — that
each component gets the collaborators it needs and a Settings change reaches all of them. It
never calls ``start()``: that would start the global input hooks and, on macOS, prompt for
Accessibility.

Skipped where ``QtWidgets`` cannot load.
"""

from __future__ import annotations

import pytest

from conftest import requires_qt_widgets

# BEFORE the imports below: they pull in QtWidgets. Hence the E402s.
requires_qt_widgets()

from omnia_desktop_clipper.app import ClipperApp  # noqa: E402
from omnia_desktop_clipper.app import clipper_app as module  # noqa: E402
from omnia_desktop_clipper.capture.clipboard import ClipboardCapture  # noqa: E402
from omnia_desktop_clipper.capture.context import ContextProvider  # noqa: E402
from omnia_desktop_clipper.settings import Config, ConfigFile  # noqa: E402


class _Triggers:
    """Stands in for the pynput listeners: a real one would start global hooks in the test run.

    Started hotkey listeners on macOS touch the main-thread-only Text Input Source manager from
    their own thread, which kills the whole test process — the very crash TriggerBridge.sync
    documents. So the wiring is checked against this recorder instead.
    """

    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.synced: list[bool] = []
        self.stopped = False

    def sync(self, *, listen_for_gestures):
        self.synced.append(listen_for_gestures)

    def stop(self):
        self.stopped = True


class _Context:
    """No accessibility session: the real providers would query the CI machine's desktop."""

    def resolve(self, selection, position=None):
        return selection


class _Capture:
    in_flight = False

    def __init__(self, selection="fox"):
        self.selection = selection

    def capture(self):
        return self.selection


@pytest.fixture
def clipper(qapp, tmp_path, monkeypatch):
    """A ClipperApp on a throwaway config file, with no real clipboard, emitter, listener or
    accessibility session."""
    path = tmp_path / "config.json"
    ConfigFile(path).save(Config(skip_in_browsers=False))
    monkeypatch.setattr(module, "ConfigFile", lambda: ConfigFile(path))
    monkeypatch.setattr(module, "TriggerBridge", _Triggers)
    monkeypatch.setattr(
        ClipboardCapture, "for_desktop", classmethod(lambda cls, **_kw: _Capture())
    )
    monkeypatch.setattr(
        ContextProvider, "for_platform", classmethod(lambda cls, *_a: _Context())
    )
    app = ClipperApp(qapp)
    yield app
    app._plus_overlay.hide()
    app._shutdown()


class TestTheWiring:
    def test_a_gesture_shows_the_pill_with_a_neutral_hint(self, clipper) -> None:
        clipper._config.lookup_enabled = (
            False  # no probe, so nothing reaches the network
        )

        clipper._show_plus(100, 100)

        assert clipper._plus_overlay.isVisible()
        assert clipper._capture.pending_word == "fox"

    def test_nothing_selected_shows_no_pill(self, clipper) -> None:
        clipper._capture._capture = _Capture(selection=None)

        clipper._show_plus(100, 100)

        assert not clipper._plus_overlay.isVisible()

    def test_new_settings_reach_every_component_and_the_file(self, clipper) -> None:
        new = Config(
            deck_name="Elsewhere",
            ankiconnect_url="http://127.0.0.1:9",
            lookup_url="http://127.0.0.1:10",
            lookup_enabled=False,
        )

        clipper._apply_config(new)

        assert clipper._capture._config is new
        assert clipper._lookup._config is new
        assert clipper._capture._client is clipper._client
        assert clipper._triggers.synced == [True]
        assert clipper._plus_overlay.button_count() == 1

    def test_the_tray_toggle_persists_the_master_switch(self, clipper) -> None:
        clipper._on_toggle_enabled(False)

        assert ConfigFile(clipper._config_file.path).load().enabled is False
        assert clipper._triggers.synced == [False]

    def test_the_hotkeys_from_the_config_reach_the_listeners(self, clipper) -> None:
        assert clipper._triggers.kwargs["hotkey"] == clipper._config.hotkey
        assert clipper._triggers.kwargs["ocr_hotkey"] == clipper._config.ocr_hotkey

    def test_quitting_releases_the_hooks(self, clipper) -> None:
        clipper._shutdown()

        assert clipper._triggers.stopped
