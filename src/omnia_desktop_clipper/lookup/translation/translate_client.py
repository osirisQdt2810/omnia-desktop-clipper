"""Ask omnia to translate a selection (``POST /translate``).

Like :mod:`omnia_desktop_clipper.lookup.phrase_check.check_client`: one model call, made only
when the user presses the button, with the user watching. Pure of PyQt6 and of any UI import,
with an injectable transport, so it unit-tests headless.
"""

from __future__ import annotations

from typing import Optional

from ..http import JsonPost, Transport
from ..search import CLIENT_NAME
from .languages import DEFAULT_TARGET
from .translation import Translation, to_translation

_TRANSLATE_PATH = "/translate"

# The same budget as a phrase check: one model call the user is waiting for.
_TIMEOUT_SECONDS = 90.0

# Used when the service does not send an ``error`` of its own.
_HTTP_HINTS = {
    400: "Anki did not understand the request.",
    403: "Anki refused the request.",
    502: "Omnia could not translate that text.",
    503: (
        "Translate is switched off.\n"
        "Turn it on in Anki (Tools → Omnia), then try again."
    ),
}

_TOO_OLD = (
    "Update Omnia to translate.\n"
    "In Anki: Tools → Add-ons → Check for Updates, then try again."
)


class TranslateError(Exception):
    """A selection could not be translated. The message is meant to be shown as-is."""


def error_message(status_code: int, service_error: str = "") -> str:
    """Turn an HTTP failure into something the user can act on.

    The service's own sentence wins, except on a 404: an omnia without this route answers
    "unknown endpoint", which does not tell anyone that the remedy is an update.
    """
    if status_code == 404:
        return _TOO_OLD
    return service_error.strip() or _HTTP_HINTS.get(
        status_code, f"Anki answered {status_code}."
    )


_default_transport = JsonPost(
    path=_TRANSLATE_PATH,
    timeout=_TIMEOUT_SECONDS,
    error_type=TranslateError,
    describe=error_message,
    late=(
        "Anki did not answer in time. The model may be slow or unreachable — "
        "try again, or select less text."
    ),
)


class TranslateClient:
    """Asks omnia for the translation of a selection."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8766",
        transport: Optional[Transport] = None,
    ) -> None:
        """Initialise the client.

        Args:
            base_url: Where omnia's lookup service listens (the same URL the lookups use).
            transport: The HTTP POST (injected in tests). Defaults to stdlib ``urllib``.
        """
        self._base_url = base_url.rstrip("/")
        self._transport = transport if transport is not None else _default_transport

    def translate(
        self, text: str, target: str = DEFAULT_TARGET, refresh: bool = False
    ) -> Translation:
        """Translate ``text`` into ``target``.

        Blocking, and slow by nature — call it from a worker thread.

        Args:
            text: The selected text.
            target: The language's English name. Sent as given, so a language set by hand in
                ``config.json`` reaches omnia.
            refresh: True to ignore omnia's remembered answer and ask again.

        Raises:
            TranslateError: If the service cannot be reached, refuses the request, or answers
                without a translation (the message is meant to be shown as-is).
        """
        selection = (text or "").strip()
        if not selection:
            raise TranslateError("There is nothing selected to translate.")
        payload = self._transport(
            f"{self._base_url}{_TRANSLATE_PATH}",
            {
                "text": selection,
                "target": target or DEFAULT_TARGET,
                "client": CLIENT_NAME,
                "refresh": bool(refresh),
            },
            {"Content-Type": "application/json"},
        )
        if not isinstance(payload, dict):
            raise TranslateError("Anki returned an unexpected response.")
        translation = to_translation(payload)
        if not translation.text:
            raise TranslateError("Omnia did not return a translation for that text.")
        return translation
