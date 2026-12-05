"""macOS and Linux: hand the clip to a windowless command-line player the OS already has.

``afplay`` ships with macOS; Linux has ALSA/PulseAudio clients and usually ``ffplay``. All of
them play without a window. Windows is absent on purpose: it spawns nothing (see
:mod:`.mci_player`).
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path

from .audio_player import AudioPlayer

# Players tried in order, per platform. The first one present on the machine wins.
_PLAYERS: dict[str, tuple[list[str], ...]] = {
    "darwin": (["afplay"],),  # always present on macOS
    "linux": (
        ["paplay"],
        ["aplay"],
        ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"],
    ),
}


class CliPlayer(AudioPlayer):
    """Spawns the first player on this platform's list that starts."""

    def __init__(
        self, platform_name: str, spawn: Callable[[list[str]], bool] | None = None
    ) -> None:
        """Initialise the player.

        Args:
            platform_name: A ``sys.platform`` value; anything unlisted gets Linux's players.
            spawn: Starts an argv detached, returning whether it launched (injected by tests).
        """
        self._candidates = _PLAYERS.get(platform_name, _PLAYERS["linux"])
        self._spawn = spawn or self._spawn_detached

    def play_file(self, path: Path) -> bool:
        """Start the first player that launches on ``path``."""
        return any(self._spawn([*player, str(path)]) for player in self._candidates)

    @staticmethod
    def _spawn_detached(argv: list[str]) -> bool:
        """Start ``argv`` detached, returning whether it launched (a missing binary is not an error)."""
        try:
            subprocess.Popen(
                argv,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,  # never write to the app's stderr
            )
        except (OSError, ValueError):
            return False
        return True
