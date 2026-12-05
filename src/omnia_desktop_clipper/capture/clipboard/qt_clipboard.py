"""The Qt clipboard accessor: the real system clipboard behind :class:`ClipboardAccessor`.

Imports PyQt6 lazily, inside the methods, so importing this module never requires it.
"""

from __future__ import annotations

from .clipboard_capture import ClipboardAccessor


class QtClipboard(ClipboardAccessor):
    """Qt-backed clipboard accessor (requires a running ``QApplication``)."""

    def __init__(self) -> None:
        from PyQt6.QtWidgets import QApplication

        clipboard = QApplication.clipboard()
        if clipboard is None:  # pragma: no cover - needs a live QApplication
            raise RuntimeError("No QApplication clipboard is available.")
        self._clipboard = clipboard

    def get_text(self) -> str:
        return self._clipboard.text()

    def set_text(self, text: str) -> None:
        self._clipboard.setText(text)

    def snapshot(self) -> object:  # pragma: no cover - needs a live QApplication
        # Deep-copy every format of the current clipboard so a later clear/copy can't mutate our
        # saved copy; this preserves non-text content (images, files) across the capture.
        from PyQt6.QtCore import QMimeData

        source = self._clipboard.mimeData()
        data = QMimeData()
        if source is not None:
            for fmt in source.formats():
                data.setData(fmt, source.data(fmt))
        return data

    def restore(
        self, snapshot: object
    ) -> None:  # pragma: no cover - needs a live QApplication
        from PyQt6.QtCore import QMimeData

        if isinstance(snapshot, QMimeData):
            self._clipboard.setMimeData(snapshot)
