"""OCR capture: read text from a screen region that can't be selected/copied.

Use OCR when there is no selectable text layer — scanned/image PDFs, screenshots and
images, and apps that expose neither copy nor accessibility. The flow: the user drags a
rectangle over the screen, that region is grabbed as a PNG, and an :class:`OcrEngine` turns
it into text (then the normal capture popup opens).

The engine + the screen grab are injected into :class:`RegionOcrCapture`, so the capture
logic unit-tests with a fake engine + fake grabber (no real screen, no OCR model download).
The concrete engine lives in :mod:`.rapid_ocr_engine`.
"""

from __future__ import annotations

import abc
from collections.abc import Callable

# A grabber takes a screen rectangle (x, y, width, height) and returns PNG bytes.
RegionGrabber = Callable[["tuple[int, int, int, int]"], bytes]


class OcrEngine(abc.ABC):
    """Turns image bytes into recognised text."""

    @abc.abstractmethod
    def image_to_text(self, png_bytes: bytes) -> str:
        """Return the recognised text for a PNG image (``""`` if none)."""


class RegionOcrCapture:
    """Capture text from a screen rectangle via a grabber + an :class:`OcrEngine`."""

    def __init__(self, engine: OcrEngine, grab_region: RegionGrabber) -> None:
        """Initialise the capture.

        Args:
            engine: The OCR engine to run on the grabbed image.
            grab_region: Callable taking ``(x, y, w, h)`` and returning PNG bytes.
        """
        self._engine = engine
        self._grab_region = grab_region

    def capture(self, region: tuple[int, int, int, int]) -> str | None:
        """Grab ``region`` (x, y, w, h), OCR it, and return the text (or ``None``)."""
        _x, _y, width, height = region
        if width <= 0 or height <= 0:
            return None
        png_bytes = self._grab_region(region)
        if not png_bytes:
            return None
        text = self._engine.image_to_text(png_bytes).strip()
        return text or None
