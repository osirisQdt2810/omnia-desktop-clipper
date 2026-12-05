"""Everything the clipper asks the operating system, behind one interface.

:class:`Desktop` is the seam — where settings live, which app is in front, where the cursor is —
with one subclass per OS (:class:`MacDesktop`, :class:`WindowsDesktop`, :class:`FallbackDesktop`)
chosen by :meth:`Desktop.for_platform`. :func:`is_browser` recognises the browsers the web
clipper covers, by either OS's way of naming an app.
"""

from __future__ import annotations

from .browsers import is_browser
from .desktop import Desktop
from .fallback import FallbackDesktop
from .macos import MacDesktop
from .windows import WindowsDesktop

__all__ = [
    "Desktop",
    "FallbackDesktop",
    "MacDesktop",
    "WindowsDesktop",
    "is_browser",
]
