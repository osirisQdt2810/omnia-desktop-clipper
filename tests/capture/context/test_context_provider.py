"""Tests for the context seam: which backend each platform gets, and the selection fallback."""

from __future__ import annotations

from omnia_desktop_clipper.capture.context import (
    ContextProvider,
    SelectionContextProvider,
)
from omnia_desktop_clipper.capture.context.macos import (
    MacAXContextProvider,
)


class TestProviders:
    def test_selection_provider_returns_selection(self) -> None:
        assert SelectionContextProvider().resolve("hello world") == "hello world"

    def test_for_platform_is_uia_on_windows(self) -> None:
        """Windows used to get the selection back as its own "context".

        That is what this test asserted until Windows had a backend: the same gesture in the
        same app produced a card with the sentence on macOS and a card with the word twice on
        Windows.
        """
        from omnia_desktop_clipper.capture.context.windows import (
            WindowsUIAContextProvider,
        )

        assert isinstance(
            ContextProvider.for_platform("win32"), WindowsUIAContextProvider
        )

    def test_for_platform_is_still_the_fallback_on_linux(self) -> None:
        """Deliberately unchanged: reading the focused window on Linux means X11 or a
        compositor-specific Wayland protocol, which is a different job from this one."""
        assert isinstance(
            ContextProvider.for_platform("linux"), SelectionContextProvider
        )

    def test_for_platform_is_ax_on_macos(self) -> None:
        assert isinstance(ContextProvider.for_platform("darwin"), MacAXContextProvider)

    def test_both_are_context_providers(self) -> None:
        assert isinstance(SelectionContextProvider(), ContextProvider)
        assert isinstance(MacAXContextProvider(), ContextProvider)
