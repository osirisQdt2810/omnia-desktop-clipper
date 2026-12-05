"""Play a note's audio clip through facilities the operating system already ships.

Why not ``PyQt6.QtMultimedia``: it imports fine in a dev venv but is **not** pulled into the
PyInstaller bundle unless explicitly collected, and even then it needs Qt's multimedia backend
plugins at runtime — the classic "works from source, silently does nothing in the .app" trap.
Everything used here is part of the OS itself, so there is no packaging risk at all: ``afplay``
on macOS, ALSA/PulseAudio clients on Linux, and ``winmm.dll`` on Windows.

**The clip must PLAY, not OPEN.** Every route here is silent and windowless. That is easy to get
wrong on Windows: handing the file to the shell (``start``) launches whatever application owns
``.mp3`` and puts a media player on screen over the panel the user was reading. Windows therefore
uses MCI — ``winmm``'s string interface — which decodes and plays the file inside this process,
showing nothing. ``afplay`` and ``paplay`` are already windowless CLIs, so those platforms were
never affected.

The clip arrives as bytes (fetched from Anki's media folder), so it is written to a temp file
first — every one of these players takes a path, not a stream.
"""

from __future__ import annotations

import abc
import os
import sys
import tempfile
from pathlib import Path


class AudioPlayer(abc.ABC):
    """Plays a clip silently and without a window — one subclass per way an OS can do that."""

    @classmethod
    def for_platform(cls, platform_name: str | None = None) -> AudioPlayer:
        """Return the player for ``platform_name`` (a ``sys.platform`` value; default: this OS).

        Windows plays in-process through MCI; everything else hands the file to a windowless CLI
        player. The subclasses are imported here rather than at module scope: each imports this
        module for the base class.
        """
        platform_name = sys.platform if platform_name is None else platform_name
        if platform_name.startswith("win"):
            from .mci_player import MciPlayer

            return MciPlayer()
        from .cli_player import CliPlayer

        return CliPlayer(platform_name)

    def play_bytes(self, data: bytes, filename: str = "") -> bool:
        """Play an audio clip, returning whether a player could be started.

        Never raises and never blocks: playback is fire-and-forget, so a long clip cannot freeze
        the lookup panel and a missing player just reports ``False`` for the caller to surface.

        Args:
            data: The clip's bytes (as fetched from Anki's collection media).
            filename: The original name, used only for its extension so the player picks the
                right decoder.
        """
        if not data:
            return False
        suffix = Path(filename).suffix if filename else ""
        try:
            path = self._temp_copy(data, suffix)
        except OSError:
            return False
        return self.play_file(path)

    @abc.abstractmethod
    def play_file(self, path: Path) -> bool:
        """Start playing the clip at ``path``; return whether playback started. Never raises."""

    @staticmethod
    def _temp_copy(data: bytes, suffix: str) -> Path:
        """Write ``data`` to a temp file the player can open, and return its path.

        The file deliberately OUTLIVES this call: the player is a separate process that opens it
        after we return, so it must not be auto-deleted. It lands in the OS temp directory and is
        cleaned up with the rest of it.
        """
        descriptor, name = tempfile.mkstemp(suffix=suffix or ".mp3")
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
        return Path(name)
