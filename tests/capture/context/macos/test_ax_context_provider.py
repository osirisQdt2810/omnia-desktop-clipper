"""Tests for the macOS Accessibility backend's ``resolve`` (the AX session itself is stubbed)."""

from __future__ import annotations

from omnia_desktop_clipper.capture.context.macos import (
    MacAXContextProvider,
)


class TestMacAXResolve:
    """resolve() uses the focused text when available and always degrades to the selection."""

    def test_extracts_sentence_when_surrounding_text_available(
        self, monkeypatch
    ) -> None:
        prov = MacAXContextProvider()
        monkeypatch.setattr(
            prov, "_surrounding_text", lambda selection: "Intro. The word is here. End."
        )
        assert prov.resolve("word") == "The word is here."

    def test_falls_back_when_ax_unavailable(self, monkeypatch) -> None:
        prov = MacAXContextProvider()

        def boom(selection: str) -> str:
            raise RuntimeError("no Accessibility permission")

        monkeypatch.setattr(prov, "_surrounding_text", boom)
        assert prov.resolve("word") == "word"

    def test_falls_back_when_selection_not_in_surrounding_text(
        self, monkeypatch
    ) -> None:
        prov = MacAXContextProvider()
        monkeypatch.setattr(
            prov, "_surrounding_text", lambda selection: "completely different text"
        )
        assert prov.resolve("word") == "word"

    def test_falls_back_when_no_container_found(self, monkeypatch) -> None:
        # The AX search found nothing (PDF image, unsupported app) -> the selection stands.
        prov = MacAXContextProvider()
        monkeypatch.setattr(prov, "_surrounding_text", lambda selection: "")
        assert prov.resolve("word") == "word"

    def test_empty_selection_returns_empty(self) -> None:
        assert MacAXContextProvider().resolve("   ") == ""
