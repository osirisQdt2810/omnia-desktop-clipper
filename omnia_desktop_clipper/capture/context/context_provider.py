"""The context seam: the sentence around a captured selection, one backend per platform.

The web clipper reads the DOM to grab the sentence around a word so the generated card has
accurate wording. The desktop equivalent asks the OS accessibility layer — macOS Accessibility
(:mod:`.macos`) or Windows UI Automation (:mod:`.windows`) — and Linux falls back to the
selection itself. Every backend degrades to returning the selection unchanged, so context
capture is always best-effort and never raises.
"""

from __future__ import annotations

import abc
import sys
from typing import Optional

# A stuck app must not freeze the capture path (the "+" is shown right after this returns).
AX_TIMEOUT_SECONDS = 1.0


class ContextProvider(abc.ABC):
    """Resolves the context (surrounding sentence) for a captured selection."""

    @classmethod
    def for_platform(cls, platform_name: str | None = None) -> ContextProvider:
        """Return the best context provider for the platform.

        macOS gets :class:`~.macos.MacAXContextProvider` (Accessibility) and Windows
        :class:`~.windows.WindowsUIAContextProvider` (UI Automation); both fall back to the
        selection on any failure. Linux still gets :class:`SelectionContextProvider`, whose
        "context" is the selection itself — reading the focused window's text there means X11 or
        a compositor-specific Wayland protocol, which is a different job from this one.

        The backends are imported HERE, not at module scope: each imports this module for the
        seam it implements, so a top-level import would be circular. Their own OS dependencies
        (pyobjc, COM) stay lazy inside them.

        Args:
            platform_name: A ``sys.platform`` override (for tests). Defaults to the running OS.
        """
        platform_name = sys.platform if platform_name is None else platform_name
        if platform_name == "darwin":
            from .macos.ax_context_provider import MacAXContextProvider

            return MacAXContextProvider()
        if platform_name.startswith("win"):
            from .windows.uia_context_provider import WindowsUIAContextProvider

            return WindowsUIAContextProvider()
        return SelectionContextProvider()

    @abc.abstractmethod
    def resolve(
        self, selection: str, position: Optional[tuple[int, int]] = None
    ) -> str:
        """Return the context for ``selection`` (falls back to ``selection`` itself).

        Args:
            selection: The captured text.
            position: Screen ``(x, y)`` where the gesture happened. When given it is the
                strongest signal available — see :meth:`~.macos.MacAXContextProvider.resolve`.
        """


class SelectionContextProvider(ContextProvider):
    """Universal fallback: the context IS the selection (no OS support needed)."""

    def resolve(
        self, selection: str, position: Optional[tuple[int, int]] = None
    ) -> str:
        return selection
