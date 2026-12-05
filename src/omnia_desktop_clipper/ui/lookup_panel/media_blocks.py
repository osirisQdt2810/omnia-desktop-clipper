"""A field's audio and images in the lookup panel, fetched from Anki only when asked for.

Fetching is a round-trip to Anki, so it happens on demand — a Play button, a "Show image"
button — rather than for every field of every result. The bytes come back on the UI thread
through the ``request_media`` seam; a clip goes to the OS player, an image becomes a bounded
thumbnail, and a failure says which failure it was.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from ...audio import AudioPlayer
from ..style.flow_layout import flow_widget

# Thumbnails are bounded: a full-size card image would push the panel past the screen edge.
_IMAGE_MAX_WIDTH = 360
_IMAGE_MAX_HEIGHT = 260

#: ``(filename, on_ready)`` — fetch a media file OFF the UI thread, call ``on_ready`` back on it.
MediaRequest = Callable[[str, Callable[[object], None]], None]


class MediaBlocks:
    """Builds the Play and Show-image controls for a field, wired to a media fetcher."""

    def __init__(
        self,
        request_media: Optional[MediaRequest],
        player: Optional[AudioPlayer] = None,
    ) -> None:
        """Initialise the builder.

        Args:
            request_media: The fetcher. ``None`` means media stays a badge (no controls).
            player: Plays a fetched clip. Defaults to this platform's player.
        """
        self._request_media = request_media
        self._player = player if player is not None else AudioPlayer.for_platform()

    @property
    def available(self) -> bool:
        """Whether media can be fetched at all (the clip lives in Anki's media folder too)."""
        return self._request_media is not None

    def audio_block(self, filenames: tuple[str, ...]) -> QWidget:
        """A Play button per clip — a pronunciation you cannot hear is just a dead badge."""
        holder, row = flow_widget(spacing=6)
        for name in filenames:
            button = QPushButton("▶ Play" if len(filenames) == 1 else f"▶ {name[:18]}")
            button.setObjectName("lookupAction")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setToolTip(name)
            button.clicked.connect(
                lambda _checked=False, target=name, btn=button: self._play(target, btn)
            )
            row.addWidget(button)
        return holder

    def _play(self, filename: str, button: QPushButton) -> None:
        """Fetch the clip (off the UI thread) and hand it to the OS player."""
        original = button.text()
        button.setEnabled(False)
        button.setText("…")

        def ready(data: object) -> None:
            fetched = isinstance(data, (bytes, bytearray)) and bool(data)
            ok = fetched and self._player.play_bytes(bytes(data), filename)
            button.setText(original if ok else "unavailable")
            if not ok:
                # A button is too narrow for the reason, so it goes where there is room.
                button.setToolTip(
                    "The audio could not be played on this system."
                    if fetched
                    else f"Anki did not return {filename}."
                )
            button.setEnabled(True)

        self._request_media(filename, ready)

    def image_block(self, filenames: tuple[str, ...]) -> QWidget:
        """A 'Show image' button that loads the picture in place when clicked."""
        holder = QWidget()
        layout = QVBoxLayout(holder)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        button = QPushButton(
            f"🖼 Show image{'' if len(filenames) == 1 else f's ({len(filenames)})'}"
        )
        button.setObjectName("lookupAction")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(button, 0, Qt.AlignmentFlag.AlignLeft)

        def load() -> None:
            button.setEnabled(False)
            button.setText("Loading…")
            remaining = {"count": len(filenames)}

            def done() -> None:
                remaining["count"] -= 1
                if remaining["count"] <= 0:
                    button.hide()

            for name in filenames:
                self._request_media(
                    name,
                    lambda data, target=layout, cb=done: (
                        self._place_image(target, data),
                        cb(),
                    ),
                )

        button.clicked.connect(load)
        return holder

    @staticmethod
    def _place_image(layout: QVBoxLayout, data: object) -> None:
        """Render fetched bytes as a bounded thumbnail, or say WHY there is no thumbnail.

        The two failures need telling apart. No bytes means the fetch itself failed -- the file
        is missing from the collection, or the media route is not answering -- and the user can
        do something about that. Bytes that will not decode mean the file arrived but Qt has no
        plugin for its format, which is a different problem with a different fix. A single
        "Image unavailable" for both is what sent this bug to me as "it just says unavailable".
        """
        label = QLabel()
        pixmap = QPixmap()
        if isinstance(data, (bytes, bytearray)) and pixmap.loadFromData(bytes(data)):
            # Bound it: a full-size card image would blow the panel past the screen.
            label.setPixmap(
                pixmap.scaled(
                    _IMAGE_MAX_WIDTH,
                    _IMAGE_MAX_HEIGHT,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        elif isinstance(data, (bytes, bytearray)) and data:
            label.setText("Image format not supported")
            label.setObjectName("lookupSubtitle")
        else:
            label.setText("Image not found in Anki")
            label.setObjectName("lookupSubtitle")
        layout.addWidget(label)
