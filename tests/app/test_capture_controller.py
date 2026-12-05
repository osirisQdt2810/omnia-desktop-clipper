"""Tests for ``CaptureController``: every capture path, driven with fakes instead of the OS.

The controller used to be methods of the tray app, reachable only by constructing the whole
application. Split out, with its collaborators injected, the guards that decide whether a
capture happens at all — the master switch, a capture already in flight, a browser in front —
and what the user is told each time can be checked directly.

Skipped where ``QtWidgets`` cannot load (the module imports the confirm popup).
"""

from __future__ import annotations

import pytest

from conftest import requires_qt_widgets

# BEFORE the imports below: they pull in QtWidgets. Hence the E402s.
requires_qt_widgets()

from omnia_desktop_clipper.anki import AnkiConnectError  # noqa: E402
from omnia_desktop_clipper.app import CaptureController  # noqa: E402
from omnia_desktop_clipper.app import capture_controller as module  # noqa: E402
from omnia_desktop_clipper.settings import Config  # noqa: E402


class _Capture:
    def __init__(self, selection="fox", raises=None, in_flight=False):
        self.selection = selection
        self.raises = raises
        self.in_flight = in_flight
        self.calls = 0

    def capture(self):
        self.calls += 1
        if self.raises is not None:
            raise self.raises
        return self.selection


class _Context:
    def __init__(self):
        self.asked: list[tuple] = []

    def resolve(self, selection, position=None):
        self.asked.append((selection, position))
        return f"The quick brown {selection} jumps."


class _Client:
    def __init__(self, raises=None):
        self.added: list[tuple] = []
        self.raises = raises

    def add_note(self, word, context, **kwargs):
        if self.raises is not None:
            raise self.raises
        self.added.append((word, context, kwargs["deck"]))
        return 1


class _Desktop:
    def __init__(self, browser=False):
        self.browser = browser

    def browser_in_front(self):
        return self.browser

    def cursor_pos(self):
        return (0, 0)


class _Ocr:
    def __init__(self, text="fox\nThe quick brown fox."):
        self.text = text

    def capture(self, region):
        return self.text


def _controller(*, config=None, capture=None, client=None, desktop=None, ocr=None):
    toasts: list[tuple[str, str]] = []
    controller = CaptureController(
        config=config or Config(auto_add=True),
        client=client or _Client(),
        notify=lambda title, message: toasts.append((title, message)),
        desktop=desktop or _Desktop(),
        capture=capture or _Capture(),
        context=_Context(),
        ocr=ocr or _Ocr(),
    )
    return controller, toasts


class TestTheHotkeyCapture:
    def test_a_selection_is_added_and_said(self) -> None:
        client = _Client()
        controller, toasts = _controller(client=client)

        controller.capture_and_add()

        assert client.added == [("fox", "The quick brown fox jumps.", "Omnia Capture")]
        assert toasts[-1][1] == "Added to Anki: fox"

    def test_the_master_switch_off_captures_nothing(self) -> None:
        capture = _Capture()
        controller, toasts = _controller(config=Config(enabled=False), capture=capture)

        controller.capture_and_add()

        assert capture.calls == 0 and toasts == []

    def test_a_capture_in_flight_is_dropped_but_said(self) -> None:
        capture = _Capture(in_flight=True)
        controller, toasts = _controller(capture=capture)

        controller.capture_and_add()

        assert capture.calls == 0
        assert "Already capturing" in toasts[-1][1]

    def test_a_failing_capture_toasts_rather_than_crashing(self) -> None:
        controller, toasts = _controller(
            capture=_Capture(raises=RuntimeError("no perm"))
        )

        controller.capture_and_add()

        assert toasts[-1][0].endswith("capture failed")
        assert "no perm" in toasts[-1][1]

    def test_nothing_selected_is_said(self) -> None:
        controller, toasts = _controller(capture=_Capture(selection=None))

        controller.capture_and_add()

        assert toasts[-1][1] == "Nothing was selected to capture."

    def test_an_ankiconnect_failure_is_said(self) -> None:
        controller, toasts = _controller(
            client=_Client(raises=AnkiConnectError("down"))
        )

        controller.capture_and_add()

        assert toasts[-1] == ("Omnia Desktop Clipper — failed", "down")

    def test_a_long_capture_is_shortened_in_the_toast(self) -> None:
        controller, toasts = _controller(capture=_Capture(selection="x" * 80))

        controller.capture_and_add()

        assert toasts[-1][1] == "Added to Anki: " + "x" * 39 + "…"


class TestTheGestureCapture:
    def test_it_holds_the_capture_until_the_plus_is_clicked(self) -> None:
        client = _Client()
        controller, _toasts = _controller(client=client)

        assert controller.capture_at(10, 20) == "fox"
        assert controller.pending_word == "fox"
        assert controller.gesture_pos == (10, 20)
        assert client.added == []

        controller.add_pending()

        assert client.added and controller.pending_word == ""

    def test_the_gesture_point_reaches_the_context_resolver(self) -> None:
        controller, _toasts = _controller()

        controller.capture_at(10, 20)

        assert controller._context.asked == [("fox", (10, 20))]

    def test_a_pending_capture_is_added_once(self) -> None:
        client = _Client()
        controller, _toasts = _controller(client=client)
        controller.capture_at(10, 20)

        controller.add_pending()
        controller.add_pending()

        assert len(client.added) == 1

    @pytest.mark.parametrize(
        "kwargs",
        [
            {"config": Config(enabled=False)},
            {"capture": _Capture(in_flight=True)},
            {"capture": _Capture(raises=RuntimeError("x"))},
            {"capture": _Capture(selection=None)},
        ],
        ids=["switched-off", "in-flight", "capture-error", "nothing-selected"],
    )
    def test_no_selection_means_no_plus(self, kwargs) -> None:
        controller, toasts = _controller(**kwargs)

        assert controller.capture_at(10, 20) is None
        assert controller.pending_word == "" and toasts == []

    def test_a_browser_in_front_is_left_to_the_web_clipper(self) -> None:
        capture = _Capture()
        controller, _toasts = _controller(
            capture=capture, desktop=_Desktop(browser=True)
        )

        assert controller.capture_at(10, 20) is None
        assert capture.calls == 0

    def test_the_browser_hand_off_can_be_switched_off(self) -> None:
        controller, _toasts = _controller(
            config=Config(auto_add=True, skip_in_browsers=False),
            desktop=_Desktop(browser=True),
        )

        assert controller.capture_at(10, 20) == "fox"


class TestTheOcrCapture:
    @pytest.fixture
    def region(self, monkeypatch):
        """The drag-select overlay, answering at once instead of running a modal loop."""

        class _Overlay:
            def select_region(self):
                return (0, 0, 100, 40)

        monkeypatch.setattr(module, "RegionSelectOverlay", _Overlay)

    def test_the_first_line_is_the_word_and_the_block_is_the_context(
        self, region
    ) -> None:
        client = _Client()
        controller, _toasts = _controller(client=client)

        controller.capture_ocr_and_add()

        assert client.added == [("fox", "fox\nThe quick brown fox.", "Omnia Capture")]

    def test_no_text_is_said(self, region) -> None:
        controller, toasts = _controller(ocr=_Ocr(text=None))

        controller.capture_ocr_and_add()

        assert toasts[-1][1] == "No text found in the selected region."


class TestNewSettings:
    def test_an_update_is_what_the_next_capture_uses(self) -> None:
        first, second = _Client(), _Client()
        controller, _toasts = _controller(client=first)

        controller.update(Config(auto_add=True, deck_name="Other"), second)
        controller.capture_and_add()

        assert first.added == []
        assert second.added[0][2] == "Other"
