"""Tests for ``TriggerBridge``: what a pynput thread detects arrives on the Qt main thread.

The listeners themselves are pynput's; what is checked here is the hop. A gesture fired on a
worker thread must be delivered on the thread the bridge lives on, and with integer
coordinates — pynput reports floats, and a float marshalled into the queued ``int`` slot
arrives as garbage, putting the "+" at an absurd off-screen position.

Needs only ``QtCore`` (an event loop), so it runs on every platform.
"""

from __future__ import annotations

import threading
import time

import pytest

pytest.importorskip("PyQt6.QtCore")

from omnia_desktop_clipper.app import TriggerBridge


def _drain(qapp, predicate, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        qapp.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    return False


def _bridge(seen: list):
    return TriggerBridge(
        hotkey="<ctrl>+<shift>+a",
        ocr_hotkey="<ctrl>+<shift>+o",
        on_capture=lambda: seen.append(("capture", threading.get_ident())),
        on_ocr=lambda: seen.append(("ocr", threading.get_ident())),
        on_gesture=lambda x, y: seen.append(((x, y), threading.get_ident())),
    )


class TestTheHopToTheMainThread:
    def test_a_gesture_from_a_worker_arrives_on_the_main_thread_as_ints(
        self, qapp
    ) -> None:
        seen: list = []
        bridge = _bridge(seen)

        worker = threading.Thread(target=lambda: bridge._on_select_gesture(10.7, 20.2))
        worker.start()
        worker.join()

        assert _drain(qapp, lambda: seen)
        ((position, thread),) = seen
        assert position == (10, 20)
        assert all(isinstance(v, int) for v in position)
        assert thread == threading.get_ident()

    def test_the_hotkeys_arrive_on_the_main_thread(self, qapp) -> None:
        seen: list = []
        bridge = _bridge(seen)

        def fire():
            bridge._hotkey._callback()
            bridge._ocr_hotkey._callback()

        worker = threading.Thread(target=fire)
        worker.start()
        worker.join()

        assert _drain(qapp, lambda: len(seen) == 2)
        assert [name for name, _thread in seen] == ["capture", "ocr"]
        assert {thread for _name, thread in seen} == {threading.get_ident()}
