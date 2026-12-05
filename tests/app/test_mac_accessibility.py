"""Tests for ``MacAccessibility``: macOS-only, and warming each frontmost app through the warmer.

The pyobjc calls themselves need a live macOS session and a grant; what is checked here is the
part that decides whether they happen — every platform but macOS does nothing at all, which is
what keeps Windows from spawning a thread per foreground app that only fails to import
ApplicationServices.

Needs only ``QtCore`` (the warm-up timer), so it runs on every platform.
"""

from __future__ import annotations

import pytest

pytest.importorskip("PyQt6.QtCore")

from PyQt6.QtCore import QObject

from omnia_desktop_clipper.app import MacAccessibility


class _Desktop:
    def __init__(self, pid=4242):
        self.pid = pid

    def frontmost_pid(self):
        return self.pid


class _Warmer:
    def __init__(self):
        self.ensured: list = []

    def ensure(self, pid):
        self.ensured.append(pid)
        return True


def _accessibility(qapp, platform_name):
    warmer = _Warmer()
    parent = QObject()
    accessibility = MacAccessibility(
        _Desktop(), parent, warmer=warmer, platform_name=platform_name
    )
    return accessibility, warmer, parent


class TestOnlyOnMacOS:
    @pytest.mark.parametrize("platform_name", ["win32", "linux"])
    def test_elsewhere_nothing_is_warmed(self, qapp, platform_name) -> None:
        accessibility, warmer, _parent = _accessibility(qapp, platform_name)

        accessibility._warm_frontmost()

        assert warmer.ensured == []

    @pytest.mark.parametrize("platform_name", ["win32", "linux"])
    def test_elsewhere_prepare_touches_no_pyobjc(
        self, qapp, platform_name, monkeypatch
    ) -> None:
        accessibility, _warmer, _parent = _accessibility(qapp, platform_name)

        def forbidden():
            raise AssertionError("pyobjc was called off macOS")

        monkeypatch.setattr(accessibility, "_warm_trust_cache", forbidden)
        monkeypatch.setattr(accessibility, "_request_accessibility", forbidden)

        accessibility.prepare()

    def test_on_macos_the_frontmost_pid_is_warmed(self, qapp) -> None:
        accessibility, warmer, _parent = _accessibility(qapp, "darwin")

        accessibility._warm_frontmost()

        assert warmer.ensured == [4242]

    def test_the_warm_up_runs_only_between_start_and_stop(self, qapp) -> None:
        accessibility, _warmer, _parent = _accessibility(qapp, "darwin")

        accessibility.start()
        running = accessibility._timer.isActive()
        accessibility.stop()

        assert running and not accessibility._timer.isActive()
