"""The default AnkiConnect transport: POST the request as JSON with stdlib ``urllib``.

Injectable by design — :class:`~.connect_client.AnkiConnectClient` takes any
``(url, request) -> response`` callable — so the client tests with a fake and carries no hard
HTTP dependency.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from .errors import AnkiConnectTransportError

_DEFAULT_TIMEOUT_SECONDS = 10.0


def urllib_transport(url: str, request: dict[str, Any]) -> dict[str, Any]:
    """Default transport: POST ``request`` as JSON via stdlib ``urllib``.

    Args:
        url: The AnkiConnect endpoint URL.
        request: The request body to serialise as JSON.

    Returns:
        The parsed JSON response dict.

    Raises:
        AnkiConnectTransportError: On an unsupported URL scheme, a connection
            failure, or a non-JSON / unexpected response.
    """
    if not url.startswith(("http://", "https://")):
        raise AnkiConnectTransportError(f"Unsupported AnkiConnect URL scheme: {url!r}")
    payload = json.dumps(request).encode("utf-8")
    http_request = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(
            http_request, timeout=_DEFAULT_TIMEOUT_SECONDS
        ) as response:
            body = response.read()
    except (urllib.error.URLError, OSError) as exc:
        raise AnkiConnectTransportError(
            f"Could not reach AnkiConnect at {url}. Make sure Anki is running with "
            f"the AnkiConnect add-on. Underlying error: {exc}"
        ) from exc
    try:
        decoded = json.loads(body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise AnkiConnectTransportError(
            "AnkiConnect returned a non-JSON response."
        ) from exc
    if not isinstance(decoded, dict):
        raise AnkiConnectTransportError(
            "AnkiConnect returned an unexpected response shape."
        )
    return decoded
