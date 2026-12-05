"""The clipper's settings: the :class:`Config` model and the :class:`ConfigFile` it lives in.

The on-disk names — ``config.json`` and every key in it — are a contract with existing
installs and never change.
"""

from __future__ import annotations

from .config import Config, default_hotkey, default_ocr_hotkey
from .config_file import ConfigFile

__all__ = ["Config", "ConfigFile", "default_hotkey", "default_ocr_hotkey"]
