"""Tests for the ``AudioPlayer`` seam: the per-platform choice, and what every player shares.

The shared half is the part that runs before any player: an empty clip never touches the disk,
and no route anywhere in the package uses the shell's open verb — the one that put a media
player on screen on Windows instead of playing the sound.
"""

from __future__ import annotations

import pathlib

from omnia_desktop_clipper import audio
from omnia_desktop_clipper.audio import AudioPlayer, MciPlayer


class TestWhatEveryPlayerShares:
    def test_no_data_never_touches_the_disk(self, monkeypatch) -> None:
        def forbidden(data, suffix):
            raise AssertionError("a temp file was written for an empty clip")

        monkeypatch.setattr(AudioPlayer, "_temp_copy", staticmethod(forbidden))

        assert MciPlayer(send=lambda _c: 0).play_bytes(b"", "clip.mp3") is False

    def test_an_unwritable_temp_dir_is_false_not_a_crash(self, monkeypatch) -> None:
        def unwritable(data, suffix):
            raise OSError("disk full")

        monkeypatch.setattr(AudioPlayer, "_temp_copy", staticmethod(unwritable))

        assert MciPlayer(send=lambda _c: 0).play_bytes(b"ID3", "clip.mp3") is False

    def test_the_clip_keeps_its_extension_so_the_decoder_is_right(
        self, monkeypatch
    ) -> None:
        played: list[pathlib.Path] = []

        class _Recording(AudioPlayer):
            def play_file(self, path):
                played.append(path)
                return True

        assert _Recording().play_bytes(b"OggS", "word.ogg") is True
        assert played[0].suffix == ".ogg"
        played[0].unlink()

    def test_the_shell_open_verb_is_gone(self) -> None:
        """`start` launches the file's associated application; that IS the bug."""
        package = pathlib.Path(audio.__file__).parent
        for source in package.glob("*.py"):
            text = source.read_text(encoding="utf-8")
            assert (
                '"start"' not in text
            ), f"the shell's open verb is used in {source.name}"
