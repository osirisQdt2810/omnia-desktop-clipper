"""Tests for clip playback on macOS and Linux (``CliPlayer``).

These were never the bug — ``afplay``, ``paplay`` and ``ffplay -nodisp`` are windowless already
(see ``test_mci_player.py`` for what was) — and the Windows fix must not have moved them.
"""

from __future__ import annotations

import pytest

from omnia_desktop_clipper.audio import AudioPlayer, CliPlayer
from omnia_desktop_clipper.audio import cli_player as module


class TestTheOtherPlatformsStillSpawn:
    @pytest.mark.parametrize(
        ("platform", "expected"), [("darwin", "afplay"), ("linux", "paplay")]
    )
    def test_a_windowless_cli_is_used(self, platform, expected, tmp_path) -> None:
        spawned: list[list[str]] = []
        player = CliPlayer(platform, spawn=lambda argv: spawned.append(argv) or True)

        assert player.play_file(tmp_path / "clip.mp3") is True
        assert spawned[0][0] == expected

    @pytest.mark.parametrize("platform", ["darwin", "linux"])
    def test_these_platforms_get_the_cli_player(self, platform) -> None:
        assert isinstance(AudioPlayer.for_platform(platform), CliPlayer)

    def test_linux_falls_through_to_the_next_player(self, tmp_path) -> None:
        tried: list[str] = []

        def only_ffplay(argv):
            tried.append(argv[0])
            return argv[0] == "ffplay"

        assert (
            CliPlayer("linux", spawn=only_ffplay).play_file(tmp_path / "c.mp3") is True
        )
        assert tried == ["paplay", "aplay", "ffplay"]

    def test_windows_is_not_in_the_spawn_table(self) -> None:
        """Windows back in the spawn table can only mean a window again."""
        assert "win32" not in module._PLAYERS
