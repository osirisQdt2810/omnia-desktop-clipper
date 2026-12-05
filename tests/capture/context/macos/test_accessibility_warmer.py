"""Tests for ``AccessibilityWarmer``: each app is warmed once, off the caller's thread."""

from __future__ import annotations

from omnia_desktop_clipper.capture.context.macos import (
    AccessibilityWarmer,
)


class TestAccessibilityWarmer:
    """Warms each app once, off the caller's thread."""

    def _warmer(self, warmed):
        return AccessibilityWarmer(warm=warmed.append, spawn=lambda work: work())

    def test_warms_a_new_pid_once(self):
        warmed: list[int] = []
        warmer = self._warmer(warmed)
        assert warmer.ensure(1234) is True
        assert warmed == [1234]

    def test_second_call_for_same_pid_is_a_noop(self):
        warmed: list[int] = []
        warmer = self._warmer(warmed)
        warmer.ensure(1234)
        assert warmer.ensure(1234) is False
        assert warmed == [1234]  # not warmed again

    def test_tracks_each_app_separately(self):
        warmed: list[int] = []
        warmer = self._warmer(warmed)
        warmer.ensure(1)
        warmer.ensure(2)
        warmer.ensure(1)
        assert warmed == [1, 2]

    def test_none_pid_is_ignored(self):
        warmed: list[int] = []
        assert self._warmer(warmed).ensure(None) is False
        assert warmed == []

    def test_warm_runs_off_the_callers_thread(self):
        # The spawn seam is what keeps a slow/unresponsive app from blocking the Qt main thread.
        spawned: list = []
        warmer = AccessibilityWarmer(warm=lambda pid: None, spawn=spawned.append)
        warmer.ensure(99)
        assert len(spawned) == 1 and callable(spawned[0])
