"""Tests for clip playback on Windows (``MciPlayer``).

The reported bug: clicking a clip in the lookup panel **opened** an audio file instead of
playing it. Windows handed the temp file to the shell, which launched whatever application owns
`.mp3` and put a media player on screen over the panel the user was reading. Nothing was broken
-- `start` did exactly what it says -- but "open the file" is not "play the sound".

macOS and Linux were never affected (see ``test_cli_player.py``), so these tests are about the
Windows path: it plays in-process through MCI and spawns nothing.
"""

from __future__ import annotations

import pytest

from omnia_desktop_clipper.audio import AudioPlayer, MciPlayer
from omnia_desktop_clipper.audio import mci_player as module


class _Mci:
    """Records the MCI command strings, answering each with a scripted return code."""

    def __init__(self, codes: dict[str, int] | None = None) -> None:
        self.commands: list[str] = []
        self._codes = codes or {}

    def __call__(self, command: str) -> int:
        self.commands.append(command)
        for prefix, code in self._codes.items():
            if command.startswith(prefix):
                return code
        return 0

    def verbs(self) -> list[str]:
        return [c.split()[0] for c in self.commands]


@pytest.fixture
def no_disk(tmp_path, monkeypatch):
    """Route the temp copy to a fixed path, so no test writes a real temp file."""
    monkeypatch.setattr(
        AudioPlayer,
        "_temp_copy",
        staticmethod(lambda data, suffix: tmp_path / "clip.mp3"),
    )
    return tmp_path / "clip.mp3"


class TestWindowsPlaysRatherThanOpens:
    def test_windows_gets_the_in_process_player(self) -> None:
        """The regression. Spawning anything on Windows is what put a window on screen."""
        assert isinstance(AudioPlayer.for_platform("win32"), MciPlayer)

    def test_no_process_is_spawned_at_all(self, no_disk, monkeypatch) -> None:
        import subprocess

        def forbidden(*args, **kwargs):
            raise AssertionError(f"a process was spawned on Windows: {args}")

        monkeypatch.setattr(subprocess, "Popen", forbidden)
        mci = _Mci()

        assert MciPlayer(send=mci).play_bytes(b"ID3 fake", "clip.mp3") is True
        assert mci.verbs() == ["close", "open", "play"]

    def test_it_opens_then_plays(self, tmp_path) -> None:
        mci = _Mci()

        assert MciPlayer(send=mci).play_file(tmp_path / "clip.mp3") is True
        assert mci.verbs() == ["close", "open", "play"]

    def test_the_path_is_quoted(self, tmp_path) -> None:
        """Anki media names carry spaces; unquoted, MCI reads the first word as the whole path."""
        mci = _Mci()
        clip = tmp_path / "a spoken word.mp3"

        MciPlayer(send=mci).play_file(clip)

        opened = next(c for c in mci.commands if c.startswith("open"))
        assert f'"{clip}"' in opened

    def test_a_previous_clip_is_closed_first(self, tmp_path) -> None:
        """One alias is reused, so opening without closing leaks an MCI device per click."""
        mci = _Mci()

        MciPlayer(send=mci).play_file(tmp_path / "clip.mp3")

        assert mci.verbs()[0] == "close"
        assert mci.commands[0].endswith(module._MCI_ALIAS)


class TestWindowsFailureIsReportedNotPapered:
    def test_an_undecodable_format_reports_false(self, tmp_path) -> None:
        """The caller shows a reason; it must NOT fall back to opening a window."""
        mci = _Mci({"open": 1})

        assert MciPlayer(send=mci).play_file(tmp_path / "clip.ogg") is False
        assert "play" not in mci.verbs()

    def test_a_failed_play_does_not_leak_the_device(self, tmp_path) -> None:
        mci = _Mci({"play": 1})

        assert MciPlayer(send=mci).play_file(tmp_path / "clip.mp3") is False
        assert mci.verbs().count("close") == 2, "the opened device was left open"

    def test_a_missing_winmm_is_false_not_a_crash(self, tmp_path) -> None:
        """This runs on the Qt main thread; an escaping OSError would kill the click."""

        def explode(_command):
            raise OSError("winmm is not available")

        assert MciPlayer(send=explode).play_file(tmp_path / "clip.mp3") is False
