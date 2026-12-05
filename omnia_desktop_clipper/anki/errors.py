"""What can go wrong talking to AnkiConnect: one base error, and the two ways it fails."""

from __future__ import annotations


class AnkiConnectError(Exception):
    """Base error for any AnkiConnect interaction failure."""


class AnkiConnectProtocolError(AnkiConnectError):
    """AnkiConnect returned a non-null ``error`` for a request."""


class AnkiConnectTransportError(AnkiConnectError):
    """AnkiConnect could not be reached (connection / HTTP / decode failure)."""
