"""The concrete OCR engine: RapidOCR (ONNX Runtime) on the CPU.

Cross-platform pip wheels, no PyTorch, self-contained models — and lazy-imported, so importing
this module is free. RapidOCR returns its boxes in no particular order;
:func:`boxes_to_reading_order` (pure, unit-tested) puts them back into lines.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from .region_ocr_capture import OcrEngine


def boxes_to_reading_order(result: Sequence[Any] | None) -> str:
    """Turn RapidOCR's ``[[box, text, score], ...]`` into text in reading order.

    RapidOCR returns one entry per detected text box; ``box`` is four ``[x, y]`` corner
    points. It does not guarantee reading order (a spaced-out line can come back as
    separate word-boxes in an odd order). This groups boxes into lines (by vertical
    proximity — within 60% of a box's height), orders each line left-to-right, joins a
    line's boxes with spaces, and joins lines with newlines. Pure + unit-testable.

    Args:
        result: RapidOCR's result list (or ``None``/empty).

    Returns:
        The recognised text in reading order (``""`` when nothing was detected).
    """
    entries: list[tuple[float, float, float, str]] = []
    for item in result or []:
        if len(item) < 2:
            continue
        box, text = item[0], str(item[1]).strip()
        if not text:
            continue
        ys = [float(point[1]) for point in box]
        xs = [float(point[0]) for point in box]
        entries.append((min(ys), min(xs), max(ys) - min(ys), text))
    if not entries:
        return ""
    entries.sort(key=lambda entry: (entry[0], entry[1]))
    lines: list[list[tuple[float, float, float, str]]] = [[entries[0]]]
    for entry in entries[1:]:
        tolerance = max(lines[-1][0][2], entry[2]) * 0.6
        if abs(entry[0] - lines[-1][0][0]) <= tolerance:
            lines[-1].append(entry)
        else:
            lines.append([entry])
    ordered_lines = []
    for line in lines:
        line.sort(key=lambda entry: entry[1])
        ordered_lines.append(" ".join(entry[3] for entry in line))
    return "\n".join(ordered_lines)


class RapidOcrEngine(OcrEngine):
    """CPU OCR via RapidOCR (ONNX Runtime). Lazy-loads the model on first use."""

    def __init__(self) -> None:
        self._engine: object | None = None

    def _ensure_engine(self) -> object:
        if self._engine is None:
            from rapidocr_onnxruntime import RapidOCR

            self._engine = RapidOCR()
        return self._engine

    def image_to_text(self, png_bytes: bytes) -> str:
        """Recognise text in ``png_bytes`` and return the lines joined by newlines."""
        import io

        import numpy as np
        from PIL import Image

        image = Image.open(io.BytesIO(png_bytes)).convert("RGB")
        engine = self._ensure_engine()
        result, _elapsed = engine(np.asarray(image))  # type: ignore[operator]
        # RapidOCR returns [[box, text, score], ...] without a guaranteed order; sort into
        # reading order (lines top-to-bottom, words left-to-right) before returning.
        return boxes_to_reading_order(result)
