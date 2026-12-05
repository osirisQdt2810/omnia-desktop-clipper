"""Windows: play a clip inside this process through MCI, showing nothing.

The shell route this replaced (``start``) does not play a file, it OPENS it: Windows launches
whichever application claims ``.mp3`` and drops a media player on top of the lookup panel the
user was reading. MCI — ``winmm``'s string interface — decodes in-process and shows nothing, and
``winmm`` ships with Windows, so it adds nothing to the bundle.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from .audio_player import AudioPlayer

# One alias reused for every clip: opening a second without closing the first leaks an MCI
# device, and a user clicking through a lookup panel plays a great many clips.
_MCI_ALIAS = "omnia_clip"


class MciPlayer(AudioPlayer):
    """Plays through ``winmm``'s ``mciSendStringW``, in-process and windowless."""

    def __init__(self, send: Callable[[str], int] | None = None) -> None:
        """Initialise the player.

        Args:
            send: The MCI entry point (injected by tests). Defaults to ``winmm`` itself.
        """
        self._send = send or self._mci_send

    def play_file(self, path: Path) -> bool:
        """Play ``path`` inside this process, showing no window.

        ``play`` is asynchronous -- it returns as soon as playback starts -- which is what keeps
        this fire-and-forget and the panel responsive.

        Returns:
            Whether playback started. A format MCI cannot decode reports ``False``, and the
            caller surfaces that rather than falling back to opening a window, which is the
            thing the user did not want.
        """
        mci = self._send
        try:
            mci(f"close {_MCI_ALIAS}")  # the previous clip, if one is still open
            if mci(f'open "{path}" alias {_MCI_ALIAS}') != 0:
                return False
            if mci(f"play {_MCI_ALIAS}") != 0:
                mci(f"close {_MCI_ALIAS}")
                return False
        except OSError:
            return False
        return True

    @staticmethod
    def _mci_send(command: str) -> int:
        """Send one MCI command string, returning its error code (0 is success).

        argtypes are declared because the defaults would truncate the 64-bit pointers on the
        last two parameters.
        """
        import ctypes

        winmm = ctypes.WinDLL("winmm")
        winmm.mciSendStringW.argtypes = (
            ctypes.c_wchar_p,
            ctypes.c_wchar_p,
            ctypes.c_uint,
            ctypes.c_void_p,
        )
        winmm.mciSendStringW.restype = ctypes.c_uint
        return int(winmm.mciSendStringW(command, None, 0, None))
