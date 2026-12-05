"""Tests for putting RapidOCR's boxes back into reading order (pure; no model is loaded)."""

from __future__ import annotations

from omnia_desktop_clipper.capture.ocr import (
    boxes_to_reading_order,
)


def _box(x0: int, y0: int, x1: int, y1: int) -> list[list[int]]:
    """A RapidOCR-style 4-corner box for the rectangle (x0,y0)-(x1,y1)."""
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


class TestReadingOrder:
    def test_orders_words_left_to_right_on_one_line(self) -> None:
        # RapidOCR returns the word boxes out of order; they share a line -> space-joined L-R.
        result = [
            [_box(300, 10, 360, 40), "brown", 0.9],
            [_box(10, 10, 70, 40), "The", 0.9],
            [_box(150, 10, 260, 40), "quick", 0.9],
        ]
        assert boxes_to_reading_order(result) == "The quick brown"

    def test_orders_multiple_lines_top_to_bottom(self) -> None:
        result = [
            [_box(10, 100, 90, 130), "second", 0.9],
            [_box(10, 10, 70, 40), "first", 0.9],
        ]
        assert boxes_to_reading_order(result) == "first\nsecond"

    def test_empty_or_none(self) -> None:
        assert boxes_to_reading_order(None) == ""
        assert boxes_to_reading_order([]) == ""
