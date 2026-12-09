"""Ask omnia what is wrong with a phrase, and what a fluent speaker would write.

The lookup panel answers *"is this word in my collection?"*. This answers the question that
comes just before it: the user is reading or writing something and is not sure the sentence is
right. Select a phrase, press the wand, and omnia sends back a **list** of small fixes — each
with its own reason — then the whole phrase rewritten with the changed words marked.

That shape is the feature, and it is why this is not "ask a model to fix my sentence". "Your
sentence should be X" teaches nothing, and one paragraph explaining six unrelated problems is
read by nobody.

Two registers, because the same sentence is wrong in different ways depending on whether it is
being said or written — *"I ain't got none"* is a mistake in an essay and ordinary in
conversation — and a corrector with one standard is wrong half the time with total confidence.

Like :mod:`omnia_desktop_clipper.lookup.regeneration.generate_client`, and for the same reasons:

* **It spends money.** One LLM call per phrase, which is why it sits behind an explicit user
  action rather than a probe. Nothing authenticates it — the service is loopback-only, so being
  able to reach it is the permission.
* **It is slow enough to matter.** Not `/generate`-slow (that is several calls filling a whole
  note); this is one call on one phrase, with the user watching. Its budget is sized for that:
  long enough for a slow model, short enough that the panel stops claiming to be busy.
* **The highlight runs come from omnia**, computed there and sent. Two implementations of
  "which words changed" is two answers to a question with one right one, and the desktop and web
  panels would slowly disagree.

Pure of PyQt6 and of any UI import, with an injectable transport, so it unit-tests headless.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from ..http import JsonPost, Transport
from ..search import CLIENT_NAME
from .correction import MODES, Correction, to_correction

_CHECK_PATH = "/check"
_SAVE_PATH = "/check/save"

# One model call on a phrase the user has selected and is watching a spinner for. Much shorter
# than /generate's five minutes on purpose: that is several calls filling a whole note and may
# reasonably be left running, where this is past the point of anything coming back. Waiting
# longer only leaves the panel lying about being busy.
_TIMEOUT_SECONDS = 90.0

# What each HTTP failure MEANS, in words that name the next action. Used when the service does
# not send an ``error`` of its own.
#
# The two that matter are told apart deliberately. 503 is "Phrase Check is switched off",
# answered by a toggle; 502 is "it ran and failed", and omnia puts the provider's own words in
# the body, which is the difference between "check your key" and "you are out of credit".
# Flattening those sends the user hunting through settings for a problem that was never there.
_HTTP_HINTS = {
    400: "Anki did not understand the request.",
    403: "Anki refused the request.",
    # An omnia that predates Phrase Check has no such endpoint and sends no body to explain it.
    # Not a setting — an update. The clipper ships separately from the add-on, so this is a
    # routine combination rather than an exotic one.
    404: (
        # Also what an omnia with Phrase Check but no SAVE route answers. One sentence covers
        # both, because the remedy is the same and the user cannot tell them apart anyway.
        "The Omnia add-on in Anki does not have this yet.\n"
        "Update it (Tools → Add-ons → Check for Updates), then try again."
    ),
    502: "Omnia could not check that phrase.",
    503: (
        "Phrase Check is switched off.\n"
        "Turn it on in Anki (Tools → Omnia), then try again."
    ),
}


class CheckError(Exception):
    """A phrase could not be checked. The message is meant to be shown as-is."""


def error_message(status_code: int, service_error: str = "") -> str:
    """Turn an HTTP failure into something the user can act on.

    The service's own ``{"error": …}`` wins when it sends one — it knows more than a status code
    does, and on a 502 it is carrying the provider's sentence, which names the thing only the
    user can fix.
    """
    message = service_error.strip()
    if message:
        return message
    return _HTTP_HINTS.get(status_code, f"Anki answered {status_code}.")


_default_transport = JsonPost(
    path=_CHECK_PATH,
    timeout=_TIMEOUT_SECONDS,
    error_type=CheckError,
    describe=error_message,
    late=(
        "Anki did not answer in time. The model may be slow or unreachable — "
        "try again, or pick a shorter phrase."
    ),
)


@dataclass(frozen=True)
class SaveResult:
    """Where a saved correction went, as omnia reports it."""

    note_id: int = 0
    deck: str = ""
    note_type: str = ""
    renamed: bool = False
    #: omnia's own sentence. Shown as-is: it names the deck, and says when the note type had to
    #: be renamed, which is the one thing about a save nobody can see for themselves.
    summary: str = ""


def _note_id(value: Any) -> int:
    """``value`` as a note id, or 0.

    Tolerant on purpose. A bare ``int()`` here raised ``ValueError`` on anything non-numeric,
    which ``LookupService.save``'s broad except turned into "The save failed unexpectedly." —
    said about a note omnia had ALREADY written, whose natural answer is to press Save again and
    write a second one. Nothing reads this field; it is not worth a duplicate note.
    """
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def to_save_result(payload: dict[str, Any]) -> SaveResult:
    """Convert the save payload into a dataclass, tolerating missing keys."""
    return SaveResult(
        note_id=_note_id(payload.get("note_id")),
        deck=str(payload.get("deck") or ""),
        note_type=str(payload.get("note_type") or ""),
        renamed=bool(payload.get("renamed")),
        summary=str(payload.get("summary") or "").strip() or "Saved to Anki.",
    )


class CheckClient:
    """Asks omnia to correct a phrase, and to keep one as a card."""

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

    def check(self, text: str, mode: str = "", refresh: bool = False) -> Correction:
        """Correct ``text``, judged as ``mode``.

        Blocking, and slow by nature — call it from a worker thread.

        Args:
            text: The selected phrase.
            mode: ``"written"``, ``"spoken"``, or empty for whatever omnia is set to. Empty is
                sent deliberately: the configured default lives in the add-on, and guessing here
                would quietly override a setting.
            refresh: True to ignore omnia's remembered answer and ask again.

        Raises:
            CheckError: If the service cannot be reached, or it refuses the request (the
                message is meant to be shown as-is).
        """
        phrase = (text or "").strip()
        if not phrase:
            raise CheckError("There is nothing selected to check.")
        payload = self._transport(
            f"{self._base_url}{_CHECK_PATH}",
            {
                "text": phrase,
                "mode": mode if mode in MODES else "",
                "refresh": bool(refresh),
            },
            {"Content-Type": "application/json"},
        )
        if not isinstance(payload, dict):
            raise CheckError("Anki returned an unexpected response.")
        return to_correction(payload)

    def save(self, text: str, mode: str = "") -> SaveResult:
        """Keep the correction for ``text`` as a note in Anki.

        The PHRASE is sent, not the correction. omnia looks it up again — almost always a cache
        hit — and builds the note itself; letting this app post note content into somebody's
        collection would be a different feature with a different risk, and this one does not
        need it.

        Blocking. Short, but it waits on Anki's main thread, so call it from a worker.

        Raises:
            CheckError: If the service cannot be reached, or it refuses (the message is meant
                to be shown as-is).
        """
        phrase = (text or "").strip()
        if not phrase:
            raise CheckError("There is nothing selected to save.")
        payload = self._transport(
            f"{self._base_url}{_SAVE_PATH}",
            # The client decides where the note goes: each clipper has its own deck and note
            # type in omnia. An older omnia ignores the key and saves where Phrase Check says.
            {
                "text": phrase,
                "mode": mode if mode in MODES else "",
                "client": CLIENT_NAME,
            },
            {"Content-Type": "application/json"},
        )
        if not isinstance(payload, dict):
            raise CheckError("Anki returned an unexpected response.")
        return to_save_result(payload)
