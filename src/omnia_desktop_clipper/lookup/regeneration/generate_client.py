"""Ask omnia to (re)generate a note's fields with Smart Notes.

The lookup panel shows what Anki already has for a word. Half the time what it shows is a
field that is empty, or wrong, or was written before the note type grew a new field — and the
answer to that is not "open Anki and find the note", it is "generate it, here". This module is
the client half of that: one ``POST {lookup_url}/generate``.

Three things separate it from :mod:`omnia_desktop_clipper.lookup.search`:

* **It mutates.** The request rewrites notes and spends the user's LLM/TTS credits, which is
  why it sits behind an explicit user action rather than a probe. Nothing authenticates it —
  the service is loopback-only, so being able to reach it is the permission.
* **It is slow.** Generation calls a provider; tens of seconds is normal. The lookup's 4 s
  deadline would time out every real request, so this has its own generous one — and its
  caller must be off the Qt main thread (see :class:`~omnia_desktop_clipper.lookup.service.LookupService`).
* **Partial success is the normal outcome.** A note's fields do not all generate: one has no
  rule, another is waiting on a field that has not been generated yet. Every field comes back
  with its own status and its own message, and showing that message is the point of the
  feature — not an error path.

Pure of PyQt6 and of any UI import, with an injectable transport, so it unit-tests headless.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Optional

from ..http import JsonPost, Transport
from ..search import CLIENT_NAME
from .generate_outcome import FieldGeneration, GenerateOutcome

# Generous on purpose: an LLM field plus a TTS clip regularly takes half a minute, and a whole
# note asks for several of them in one request. The cost of being too patient is a spinner; the
# cost of being too eager is a request that ALWAYS fails while omnia happily finishes the work.
_TIMEOUT_SECONDS = 300.0

_GENERATE_PATH = "/generate"


# What each HTTP failure MEANS, in words that name the next action. Used when the service does
# not send an ``error`` of its own.
_HTTP_HINTS = {
    400: "Anki did not understand the request.",
    401: (
        # Nothing authenticates this endpoint any more, so a 401 means one of two things — and
        # BOTH have to be named. The clipper ships separately from the add-on, so clipper-new
        # with add-on-old is routine, and that add-on still demands a token. Offering only the
        # first sends a user whose URL is perfectly correct off to change the one setting that
        # was right.
        "Either something other than Omnia answered on that port, or your Omnia add-on is out "
        "of date and still expects a password this clipper no longer sends. Update the add-on "
        "(Tools → Add-ons → Check for Updates), then check the lookup service address in "
        "Settings."
    ),
    403: "Anki refused the request.",
    409: "Switch on Smart Notes → “Regenerate from clippers” in Anki to allow this.",
    503: "Smart Notes is not available right now — is it enabled, and is Anki idle?",
}


class GenerateError(Exception):
    """The generation could not run at all (message is user-facing).

    A field that merely came back ``blocked`` or ``no_rule`` is NOT this — that is a normal
    result carrying a reason. This is "the request never happened": Anki closed, the option
    switched off, a malformed answer.
    """


def error_message(status_code: int, service_error: str = "") -> str:
    """Turn an HTTP failure into something the user can act on.

    The service's own ``{"error": …}`` wins when it sends one — it knows more than a status
    code does. The fallbacks exist because the two interesting failures (409 "the option is
    off", 503 "Smart Notes is not available") are only actionable if somebody says what to
    switch on.
    """
    message = service_error.strip()
    if message:
        return message
    return _HTTP_HINTS.get(status_code, f"Anki answered {status_code}.")


_default_transport = JsonPost(
    path=_GENERATE_PATH,
    timeout=_TIMEOUT_SECONDS,
    error_type=GenerateError,
    describe=error_message,
    late=(
        "Anki did not answer in time. Generation can take a while — "
        "check Anki, then try again."
    ),
)


class GenerateClient:
    """Asks omnia to regenerate a note's fields."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8766",
        transport: Optional[Transport] = None,
    ) -> None:
        """Initialise the client.

        Args:
            base_url: Where omnia's lookup service listens (the same URL the lookups use).
        """
        self._base_url = base_url.rstrip("/")
        self._transport = transport if transport is not None else _default_transport

    def generate(
        self, note_id: int, fields: Optional[Sequence[str]] = None
    ) -> GenerateOutcome:
        """Regenerate ``fields`` of note ``note_id`` (``None`` = the whole note).

        Blocking, and slow by nature — call it from a worker thread.

        Raises:
            GenerateError: If the service cannot be reached, or it refuses the request (the
                message is meant to be shown as-is).
        """
        body: dict[str, Any] = {
            "client": CLIENT_NAME,
            "note_id": int(note_id),
            # Explicitly null rather than omitted: "every field" is a decision, and a body
            # that states it cannot be confused with one that forgot the key.
            "fields": None if fields is None else [str(name) for name in fields],
        }
        payload = self._transport(
            f"{self._base_url}{_GENERATE_PATH}",
            body,
            {"Content-Type": "application/json"},
        )
        if not isinstance(payload, dict):
            raise GenerateError("Anki returned an unexpected response.")
        return self._to_outcome(note_id, payload, fields)

    @staticmethod
    def _to_outcome(
        note_id: int,
        payload: dict[str, Any],
        fields: Optional[Sequence[str]] = None,
    ) -> GenerateOutcome:
        """Convert the service payload into dataclasses, tolerating missing keys.

        ``fields`` is what the request asked for; it is carried on the outcome so the panel can
        settle only those, even when another request for the same note is still out.
        """
        results = []
        for raw in payload.get("results") or []:
            if not isinstance(raw, dict):
                continue
            name = str(raw.get("field") or "")
            if not name:
                continue  # a result that names no field cannot be shown anywhere
            results.append(
                FieldGeneration(
                    field=name,
                    status=str(raw.get("status") or "error"),
                    message=str(raw.get("message") or ""),
                    text=str(raw.get("text") or ""),
                    audio=tuple(str(a) for a in (raw.get("audio") or [])),
                    images=tuple(str(i) for i in (raw.get("images") or [])),
                )
            )
        return GenerateOutcome(
            note_id=int(payload.get("note_id") or note_id),
            results=tuple(results),
            requested=tuple(fields or ()),
        )
