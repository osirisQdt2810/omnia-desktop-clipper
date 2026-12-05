"""Talking to Anki through the AnkiConnect add-on: add the captured note, list the pickers.

:class:`AnkiConnectClient` reproduces the exact AnkiConnect v6 contract the Omnia web clipper
uses, so the add-on's integration gateway treats a desktop capture the same way.
"""

from __future__ import annotations

from .connect_client import ANKICONNECT_VERSION, AnkiConnectClient, Transport
from .errors import (
    AnkiConnectError,
    AnkiConnectProtocolError,
    AnkiConnectTransportError,
)

__all__ = [
    "ANKICONNECT_VERSION",
    "AnkiConnectClient",
    "AnkiConnectError",
    "AnkiConnectProtocolError",
    "AnkiConnectTransportError",
    "Transport",
]
