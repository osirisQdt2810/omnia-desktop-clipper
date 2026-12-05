"""Tests for ``RegionOcrCapture`` with a fake engine and a fake screen grab."""

from __future__ import annotations

import pytest

from omnia_desktop_clipper.capture.ocr import (
    OcrEngine,
    RegionOcrCapture,
)


class _FakeEngine(OcrEngine):
    def __init__(self, text: str) -> None:
        self._text = text
        self.seen: list[bytes] = []

    def image_to_text(self, png_bytes: bytes) -> str:
        self.seen.append(png_bytes)
        return self._text


class TestRegionOcrCapture:
    def test_grabs_region_then_ocrs_it(self) -> None:
        engine = _FakeEngine("recognised text")
        grabbed: list[tuple[int, int, int, int]] = []

        def grab(region: tuple[int, int, int, int]) -> bytes:
            grabbed.append(region)
            return b"PNGDATA"

        out = RegionOcrCapture(engine, grab).capture((10, 20, 100, 50))
        assert out == "recognised text"
        assert grabbed == [(10, 20, 100, 50)]
        assert engine.seen == [b"PNGDATA"]

    def test_zero_area_region_returns_none(self) -> None:
        cap = RegionOcrCapture(_FakeEngine("x"), lambda _r: b"P")
        assert cap.capture((0, 0, 0, 10)) is None
        assert cap.capture((0, 0, 10, 0)) is None

    def test_empty_grab_returns_none(self) -> None:
        cap = RegionOcrCapture(_FakeEngine("x"), lambda _r: b"")
        assert cap.capture((0, 0, 10, 10)) is None

    def test_blank_ocr_result_returns_none(self) -> None:
        cap = RegionOcrCapture(_FakeEngine("   \n  "), lambda _r: b"P")
        assert cap.capture((0, 0, 10, 10)) is None

    def test_ocr_engine_is_abstract(self) -> None:
        with pytest.raises(TypeError):
            OcrEngine()  # type: ignore[abstract]
