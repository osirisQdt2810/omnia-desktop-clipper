"""POST JSON to omnia's loopback service, and read the error it sends back.

The regeneration route (``/generate``), the phrase-check routes (``/check``, ``/check/save``)
and the translation route (``/translate``) talk to the same service in the same shape: a JSON body in, a JSON object out,
and on failure an ``{"error": …}`` body worth more than the status code. One transport and one
reader of that error body, rather than a copy per route that can drift.

Pure of PyQt6 (stdlib ``urllib`` only), so the clients built on it unit-test headless.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any

#: What a POST transport is: ``(url, body, headers)`` -> the parsed JSON reply. Injected in tests.
Transport = Callable[[str, "dict[str, Any]", "dict[str, str]"], "dict[str, Any]"]


def error_body(exc: urllib.error.HTTPError) -> str:
    """Read an error response's ``{"error": …}``, or ``""`` when there is none."""
    try:
        body = json.loads(exc.read().decode("utf-8"))
    except Exception:
        return ""
    return str(body.get("error") or "") if isinstance(body, dict) else ""


class JsonPost:
    """The default transport for one route: POST the body as JSON and parse the reply.

    Every failure becomes the route's own error type carrying a sentence the user can act on:
    the service's ``{"error": …}`` when it sent one (via ``describe``), "can't reach Anki" when
    nothing answered, the route's own ``late`` sentence on a timeout.
    """

    def __init__(
        self,
        *,
        path: str,
        timeout: float,
        error_type: type[Exception],
        describe: Callable[[int, str], str],
        late: str,
    ) -> None:
        """Initialise the transport.

        Args:
            path: The route's path; whatever precedes it in a URL is named as the host.
            timeout: Seconds to wait for the answer.
            error_type: The exception every failure is raised as.
            describe: ``(status code, service error) -> message`` for an HTTP failure.
            late: The message for a request that timed out.
        """
        self._path = path
        self._timeout = timeout
        self._error_type = error_type
        self._describe = describe
        self._late = late

    def __call__(
        self, url: str, body: dict[str, Any], headers: dict[str, str]
    ) -> dict[str, Any]:
        """POST ``body`` to ``url`` and return the parsed reply."""
        request = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise self._error_type(self._describe(exc.code, error_body(exc))) from exc
        except urllib.error.URLError as exc:
            host = url.rsplit(self._path, 1)[0]
            raise self._error_type(
                f"Can't reach Anki at {host}.\n"
                "• Is Anki running?\n"
                "• Is Omnia → Word Lookup switched on? (it serves this)"
            ) from exc
        except (TimeoutError, OSError) as exc:
            raise self._error_type(self._late) from exc
        except json.JSONDecodeError as exc:
            raise self._error_type("Anki returned an unreadable response.") from exc
        if not isinstance(payload, dict):
            raise self._error_type("Anki returned an unexpected response.")
        return payload
