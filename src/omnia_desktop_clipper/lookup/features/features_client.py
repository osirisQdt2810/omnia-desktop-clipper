"""Ask omnia which of this clipper's buttons to show.

Omnia (Tools → Omnia → AI → Features → Clippers) has, per clipper, a switch for each button:
look words up (the magnifier), new notes with Smart Notes (the "+"), regenerate from the lookup
panel (its ⟳ buttons) and fix a phrase (the wand). It serves them at
``GET /features?client=desktop_clipper``, along with whether it can translate a selection.

Backward compatible by construction: omnia not running, an omnia older than the switches (no
such route), or an answer of the wrong shape all mean EVERY button, which is what this app
showed before the switches existed. So :meth:`FeaturesClient.fetch` never raises.

Translate is the exception: it is newer than the switches, so an omnia that does not say
``"translate": true`` has nothing to answer the button with, and the button stays hidden.

Pure of PyQt6 (stdlib ``urllib`` only), with an injectable transport, so it unit-tests headless.
"""

from __future__ import annotations

import json
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Optional
from urllib.parse import urlencode

from ..search import CLIENT_NAME

# A loopback read of a few settings. A service that does not answer this fast is treated as
# absent rather than holding the pill back.
_TIMEOUT_SECONDS = 3.0

#: ``url -> parsed JSON``; raises on any failure. Injected in tests.
Transport = Callable[[str], Any]


@dataclass(frozen=True)
class ClipperFeatures:
    """The switches. The defaults are every button shown, except Translate."""

    lookup: bool = True
    add_note: bool = True
    regenerate: bool = True
    fix_phrase: bool = True
    translate: bool = False

    @classmethod
    def from_payload(cls, payload: Any) -> ClipperFeatures:
        """Read omnia's answer.

        Only an explicit ``false`` hides a button; anything else shows it. Translate is the
        other way round: only an explicit ``true`` shows it.
        """
        if not isinstance(payload, dict):
            return cls()
        return cls(
            lookup=payload.get("lookup") is not False,
            add_note=payload.get("add_note") is not False,
            regenerate=payload.get("regenerate") is not False,
            fix_phrase=payload.get("fix_phrase") is not False,
            translate=payload.get("translate") is True,
        )


def _urllib_transport(url: str) -> Any:
    with urllib.request.urlopen(url, timeout=_TIMEOUT_SECONDS) as response:
        return json.loads(response.read().decode("utf-8"))


class FeaturesClient:
    """Asks omnia which buttons this clipper shows."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8766",
        transport: Optional[Transport] = None,
    ) -> None:
        """Initialise the client.

        Args:
            base_url: Where omnia's lookup service listens (the same URL the lookups use).
            transport: The HTTP GET (injected in tests). Defaults to stdlib ``urllib``.
        """
        self._base_url = base_url.rstrip("/")
        self._transport = transport if transport is not None else _urllib_transport

    @property
    def url(self) -> str:
        """The URL asked: this clipper's switches."""
        return f"{self._base_url}/features?{urlencode({'client': CLIENT_NAME})}"

    def fetch(self) -> ClipperFeatures:
        """The switches omnia serves, or the defaults when it cannot say. Never raises.

        Blocking, briefly — call it from a worker thread.
        """
        try:
            payload = self._transport(self.url)
        except Exception:  # whatever went wrong, the answer is the defaults
            # Not running (refused), an older omnia (404 is an HTTPError, a URLError), a timeout,
            # an unreadable body (JSONDecodeError is a ValueError), or anything unexpected (a
            # reply cut short is an http.client.IncompleteRead): every button, as before. An
            # exception left to escape would end the worker without an answer, leaving the
            # buttons omnia showed last.
            return ClipperFeatures()
        return ClipperFeatures.from_payload(payload)
