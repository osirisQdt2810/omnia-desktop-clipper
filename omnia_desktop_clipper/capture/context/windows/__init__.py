"""Windows context: read the sentence around a selection through UI Automation.

:class:`WindowsUIAContextProvider` is the counterpart of the macOS backend, with the same
failure contract. comtypes is imported lazily, so this package imports on any platform.
"""

from __future__ import annotations

from .uia_context_provider import WindowsUIAContextProvider

__all__ = ["WindowsUIAContextProvider"]
