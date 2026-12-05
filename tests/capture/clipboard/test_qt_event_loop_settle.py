"""Tests for ``QtEventLoopSettle``: the settle wait pumps Qt's event loop instead of blocking.

Exercised without a real Qt event loop — the Qt calls are replaced by recorders — because what
matters is that the wait processes events and excludes user input, not what Qt then does.
"""

from __future__ import annotations


class TestQtEventLoopSettle:
    """The concrete settle, exercised without a real Qt (the suite installs no PyQt6)."""

    @staticmethod
    def _with_fake_qt(monkeypatch):
        """Install a fake ``PyQt6.QtWidgets.QApplication`` that counts ``processEvents``."""
        import sys
        import types

        calls = {"n": 0}

        class _FakeQApplication:
            @staticmethod
            def processEvents(flags=None) -> None:  # noqa: N802 - Qt's own spelling
                calls["n"] += 1
                calls.setdefault("flags", []).append(flags)

        class _ProcessEventsFlag:
            ExcludeUserInputEvents = "exclude-user-input"

        class _FakeQEventLoop:
            ProcessEventsFlag = _ProcessEventsFlag

        widgets = types.ModuleType("PyQt6.QtWidgets")
        widgets.QApplication = _FakeQApplication  # type: ignore[attr-defined]
        core = types.ModuleType("PyQt6.QtCore")
        core.QEventLoop = _FakeQEventLoop  # type: ignore[attr-defined]
        package = types.ModuleType("PyQt6")
        package.QtWidgets = widgets  # type: ignore[attr-defined]
        package.QtCore = core  # type: ignore[attr-defined]
        monkeypatch.setitem(sys.modules, "PyQt6", package)
        monkeypatch.setitem(sys.modules, "PyQt6.QtWidgets", widgets)
        monkeypatch.setitem(sys.modules, "PyQt6.QtCore", core)
        return calls

    def test_it_pumps_at_least_once_even_for_a_zero_wait(self, monkeypatch) -> None:
        """A zero settle must still process events — otherwise the copy is never seen.

        The loop pumps BEFORE checking the clock for exactly this reason; a
        check-first loop would return without pumping and reintroduce the bug for any
        caller that shortens the settle.
        """
        from omnia_desktop_clipper.capture.clipboard import QtEventLoopSettle

        calls = self._with_fake_qt(monkeypatch)
        QtEventLoopSettle()(0.0)

        assert calls["n"] >= 1

    def test_it_pumps_repeatedly_across_the_wait(self, monkeypatch) -> None:
        from omnia_desktop_clipper.capture.clipboard import QtEventLoopSettle

        calls = self._with_fake_qt(monkeypatch)
        QtEventLoopSettle(slice_seconds=0.001)(0.05)

        assert calls["n"] > 1

    def test_it_waits_about_as_long_as_asked(self, monkeypatch) -> None:
        """Pumping replaces the blocking wait; it must not shorten it.

        The settle exists to give the focused app time to write the clipboard. A pump loop
        that returned early would trade one empty-capture bug for another.
        """
        import time

        from omnia_desktop_clipper.capture.clipboard import QtEventLoopSettle

        self._with_fake_qt(monkeypatch)
        started = time.monotonic()
        QtEventLoopSettle(slice_seconds=0.005)(0.08)

        assert time.monotonic() - started >= 0.07

    def test_it_excludes_user_input_from_the_pump(self, monkeypatch) -> None:
        """Kept because nothing here needs input delivered, not as a re-entrancy defence.

        It is NOT one: every gesture and hotkey arrives as a queued cross-thread signal, which
        ``processEvents`` delivers whatever this flag says. Nesting is refused by
        :class:`TestCaptureRefusesToNest` instead.
        """
        from omnia_desktop_clipper.capture.clipboard import QtEventLoopSettle

        calls = self._with_fake_qt(monkeypatch)
        QtEventLoopSettle(slice_seconds=0.001)(0.02)

        assert calls["flags"], "processEvents was called with no flag at all"
        assert all(flag == "exclude-user-input" for flag in calls["flags"])
