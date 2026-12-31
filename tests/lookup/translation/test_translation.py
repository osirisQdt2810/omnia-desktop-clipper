"""Tests for reading omnia's translation off the wire."""

from __future__ import annotations

from omnia_desktop_clipper.lookup.translation import Translation, to_translation


def test_the_line_breaks_and_the_source_are_kept():
    answer = to_translation(
        {
            "translation": "Dòng một\nDòng hai",
            "target": "Vietnamese",
            "source": "English",
        }
    )

    assert answer == Translation(text="Dòng một\nDòng hai", source="English")


def test_missing_keys_are_empty():
    assert to_translation({"source": None}) == Translation(text="", source="")
