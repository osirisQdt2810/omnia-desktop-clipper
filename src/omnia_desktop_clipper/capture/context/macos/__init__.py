"""macOS context: read the sentence around a selection through the Accessibility (AX) layer.

:class:`MacAXContextProvider` finds the AX node that contains the selection (or reads the open
PDF when there is none); :class:`AccessibilityWarmer` switches each app's AX tree on before the
user selects anything in it. pyobjc is imported lazily throughout, so this package imports on
any platform.
"""

from __future__ import annotations

from .accessibility_warmer import AccessibilityWarmer, warm_accessibility
from .ax_context_provider import MacAXContextProvider

__all__ = ["AccessibilityWarmer", "MacAXContextProvider", "warm_accessibility"]
