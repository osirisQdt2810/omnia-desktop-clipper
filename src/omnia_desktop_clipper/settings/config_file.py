"""Where the configuration lives on disk, and how it is read and written.

``config.json`` in the per-OS configuration directory (see
:meth:`~omnia_desktop_clipper.platform.Desktop.config_dir`). Reading never bricks startup — a
missing, corrupt or unreadable file is the defaults — and writing is atomic.
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from pathlib import Path

from ..platform import Desktop
from .config import Config

_CONFIG_FILENAME = "config.json"


class ConfigFile:
    """The clipper's ``config.json``: load it as a :class:`Config`, save one back."""

    def __init__(self, path: Path | None = None) -> None:
        """Initialise the file.

        Args:
            path: The file to read and write. Defaults to ``config.json`` in this OS's
                configuration directory.
        """
        self._path = (
            Desktop.for_platform().config_dir() / _CONFIG_FILENAME
            if path is None
            else path
        )

    @property
    def path(self) -> Path:
        """The file this reads and writes."""
        return self._path

    def load(self) -> Config:
        """Load the config, or return defaults.

        A missing file yields a default :class:`Config`. A present file is parsed as
        JSON and merged over the defaults.

        Returns:
            The loaded (or default) :class:`Config`.
        """
        if not self._path.exists():
            return Config()
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError, OSError):
            # A corrupt/truncated/unreadable config must NOT brick startup — a mid-write crash or
            # a hand-edit typo falls back to defaults rather than raising through ClipperApp.
            return Config()
        return Config.from_dict(raw if isinstance(raw, Mapping) else {})

    def save(self, config: Config) -> None:
        """Write ``config`` as pretty JSON, creating parent directories as needed.

        Args:
            config: The config to persist.
        """
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(config.to_dict(), indent=2, ensure_ascii=False)
        # Atomic write: a crash/power-loss mid-write must not truncate config.json to a corrupt
        # state (which load() would then have to fall back from). Write a sibling temp file, then
        # os.replace — atomic on macOS/Windows/Linux — so the live file is only ever the previous
        # or the new one.
        tmp = self._path.with_name(self._path.name + ".tmp")
        tmp.write_text(payload + "\n", encoding="utf-8")
        os.replace(tmp, self._path)
