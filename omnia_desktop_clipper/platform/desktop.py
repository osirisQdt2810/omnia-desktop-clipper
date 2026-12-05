"""The desktop seam: what the clipper needs to know about the operating system it runs on.

Where its settings live, which application is in front, where the cursor is. Each answer is
different per OS, so each OS is one subclass of :class:`Desktop` (:mod:`.macos`,
:mod:`.windows`, :mod:`.fallback` for Linux and anything else) and callers ask
:meth:`Desktop.for_platform` instead of branching on ``sys.platform`` themselves.

Import-safe everywhere: every OS library (AppKit, ``ctypes.windll``, PyQt6) is imported lazily
inside the method that needs it, so the pure parts — the config directory — test headless on
any platform.
"""

from __future__ import annotations

import abc
import os
import sys
from collections.abc import Mapping
from pathlib import Path

from .browsers import is_browser


class Desktop(abc.ABC):
    """One operating system's answers to the questions the clipper asks about the desktop."""

    @classmethod
    def for_platform(cls, platform_name: str | None = None) -> Desktop:
        """Return the desktop for ``platform_name`` (a ``sys.platform`` value; default: this OS).

        The subclasses are imported here rather than at module scope: each imports this module
        for the base class, so a top-level import would be circular.
        """
        platform_name = sys.platform if platform_name is None else platform_name
        if platform_name == "darwin":
            from .macos import MacDesktop

            return MacDesktop()
        if platform_name.startswith("win"):
            from .windows import WindowsDesktop

            return WindowsDesktop()
        from .fallback import FallbackDesktop

        return FallbackDesktop()

    def config_dir(
        self,
        environ: Mapping[str, str] | None = None,
        home: Path | None = None,
    ) -> Path:
        """Return the per-OS configuration directory for the clipper.

        Args:
            environ: An environment mapping override (for tests). Defaults to ``os.environ``.
            home: A home-directory override (for tests). Defaults to ``Path.home()``.

        Returns:
            The directory (not created) where ``config.json`` should live.
        """
        return self._config_dir(
            os.environ if environ is None else environ,
            Path.home() if home is None else home,
        )

    @abc.abstractmethod
    def _config_dir(self, environ: Mapping[str, str], home: Path) -> Path:
        """This OS's configuration directory, given the environment and the home directory."""

    def frontmost_pid(self) -> int | None:
        """Return the frontmost application's process id, or ``None`` if unavailable."""
        return None

    def frontmost_app_id(self) -> str:
        """Return an identifier for the frontmost app, or ``""`` when it cannot be determined.

        Whichever this OS can give — see :func:`~.browsers.is_browser` for the two shapes.
        """
        return ""

    def browser_in_front(self) -> bool:
        """Whether the frontmost app is a browser the web clipper covers.

        Must be called on the main thread (the macOS answer touches AppKit).
        """
        return is_browser(self.frontmost_app_id())

    def cursor_pos(self) -> tuple[int, int]:
        """Return the global mouse-cursor position as ``(x, y)`` in screen pixels."""
        from PyQt6.QtGui import QCursor

        point = QCursor.pos()
        return point.x(), point.y()
