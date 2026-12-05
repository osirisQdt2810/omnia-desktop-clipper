"""Play a note's audio clip silently, with what the operating system already ships.

:class:`AudioPlayer` is the seam, chosen by :meth:`AudioPlayer.for_platform`: :class:`MciPlayer`
plays in-process on Windows, :class:`CliPlayer` hands the file to a windowless CLI elsewhere.
Nothing here is Qt — ``QtMultimedia`` is exactly the dependency this avoids.
"""

from __future__ import annotations

from .audio_player import AudioPlayer
from .cli_player import CliPlayer
from .mci_player import MciPlayer

__all__ = ["AudioPlayer", "CliPlayer", "MciPlayer"]
