"""Read text off the screen where nothing can be selected: drag a region, grab it, OCR it.

:class:`RegionOcrCapture` is the flow (injected with an :class:`OcrEngine` and a screen grabber,
so it tests without a screen or a model); :class:`RapidOcrEngine` is the CPU engine, imported
lazily so importing this package is free.
"""

from __future__ import annotations

from .rapid_ocr_engine import RapidOcrEngine, boxes_to_reading_order
from .region_ocr_capture import OcrEngine, RegionGrabber, RegionOcrCapture

__all__ = [
    "OcrEngine",
    "RapidOcrEngine",
    "RegionGrabber",
    "RegionOcrCapture",
    "boxes_to_reading_order",
]
