"""Tests for the ``/check`` and ``/check/save`` client, with an injected transport and a real one.

That the request carries the documented body and nothing else, and that each HTTP failure comes
out as a sentence someone can act on — including the one nobody would think to test, an Anki
too old to have the endpoint at all.
"""

from __future__ import annotations

import http.server
import json
import socket
import threading

import pytest

from omnia_desktop_clipper.lookup.phrase_check import (
    SPOKEN,
    CheckClient,
    CheckError,
    error_message,
)

_ANSWER = {
    "original": "I have went to the shop for buy milk.",
    "rewritten": "I went to the shop to buy milk.",
    "mode": "written",
    "already_good": False,
    "changed": True,
    "fixes": [
        {
            "before": "have went",
            "after": "went",
            "why": "A finished action at a stated time takes the simple past.",
            "kind": "grammar",
            "is_deletion": False,
        },
        {
            "before": "for buy",
            "after": "to buy",
            "why": "Purpose takes “to”.",
            "kind": "word choice",
        },
    ],
    "highlight": [
        ["I ", False],
        ["went", True],
        [" to the shop ", False],
        ["to buy", True],
        [" milk.", False],
    ],
}


def _client(answer=None, seen=None):
    """A client whose transport records the call and replies with ``answer``."""

    def transport(url, body, headers):
        if seen is not None:
            seen.append({"url": url, "body": body, "headers": headers})
        return {} if answer is None else answer

    return CheckClient("http://127.0.0.1:8766", transport=transport)


class TestTheRequest:
    def test_it_posts_the_documented_body(self):
        seen: list[dict] = []
        _client(_ANSWER, seen).check("I have went.", SPOKEN, True)

        assert seen[0]["url"] == "http://127.0.0.1:8766/check"
        assert seen[0]["body"] == {
            "text": "I have went.",
            "mode": "spoken",
            "refresh": True,
        }

    def test_no_register_is_sent_empty_rather_than_guessed(self):
        """The configured default lives in omnia; guessing here would override a setting."""
        seen: list[dict] = []
        _client(_ANSWER, seen).check("I have went.")

        assert seen[0]["body"]["mode"] == ""

    def test_a_register_nobody_recognises_is_sent_empty_too(self):
        seen: list[dict] = []
        _client(_ANSWER, seen).check("I have went.", "shouted")

        assert seen[0]["body"]["mode"] == ""

    def test_it_asks_for_json_and_nothing_else(self):
        # No credential of any kind: the socket is loopback and omnia does not authenticate.
        seen: list[dict] = []
        _client(_ANSWER, seen).check("x")

        assert seen[0]["headers"] == {"Content-Type": "application/json"}

    def test_an_empty_selection_never_leaves_the_app(self):
        asked: list[str] = []
        client = CheckClient(
            "http://h:1",
            transport=lambda url, body, headers: asked.append(url) or _ANSWER,
        )

        with pytest.raises(CheckError, match="nothing selected"):
            client.check("   ")
        assert asked == []

    def test_the_base_url_trailing_slash_is_normalised(self):
        seen: list[dict] = []
        CheckClient(
            "http://h:1/",
            transport=lambda url, body, headers: seen.append({"url": url}) or _ANSWER,
        ).check("x")

        assert seen[0]["url"] == "http://h:1/check"


class TestHttpFailures:
    """Every refusal has to name the next action."""

    def test_the_services_own_error_wins(self):
        assert (
            error_message(502, "HTTP 401: invalid api key")
            == "HTTP 401: invalid api key"
        )

    def test_an_anki_without_phrase_check_is_an_update_not_a_setting(self):
        # The one failure nobody would think to test and everybody will hit: the clipper is
        # updated separately from the add-on, so an omnia with no /check at all is routine.
        message = error_message(404)

        assert "Update it" in message
        assert "switched off" not in message, "it sent them hunting for a toggle"

    def test_503_names_the_switch_that_fixes_it(self):
        message = error_message(503)

        assert "switched off" in message
        assert "Tools → Omnia" in message

    def test_502_and_503_are_not_the_same_sentence(self):
        # "It is off" and "it ran and failed" are answered by different actions; one message for
        # both sends the user hunting through settings for a problem that was never there.
        assert error_message(502) != error_message(503)

    def test_an_unknown_code_still_says_what_happened(self):
        assert "418" in error_message(418)


class TestAgainstARealServer:
    """One end-to-end pass over real HTTP, because the transport is not exercised above."""

    @staticmethod
    def _serving(respond):
        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                # Read the body BEFORE responding. Not politeness: on Windows, answering while
                # the request body is still unread wedges the connection and the client hangs
                # until its timeout — which a green macOS/Linux run does not catch.
                self.body = self.rfile.read(length)
                respond(self)

            def log_message(self, *_args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return server

    def test_a_real_post_carries_the_body_and_no_credential(self):
        seen = {}

        def respond(request):
            seen["body"] = json.loads(request.body.decode("utf-8"))
            seen["token"] = request.headers.get("X-Omnia-Token")
            payload = json.dumps(_ANSWER).encode("utf-8")
            request.send_response(200)
            request.send_header("Content-Type", "application/json")
            request.send_header("Content-Length", str(len(payload)))
            request.end_headers()
            request.wfile.write(payload)

        server = self._serving(respond)
        try:
            correction = CheckClient(f"http://127.0.0.1:{server.server_port}").check(
                "I have went to the shop for buy milk.", SPOKEN
            )
        finally:
            server.shutdown()

        assert seen["token"] is None, "a credential reached the wire"
        assert seen["body"]["mode"] == "spoken"
        assert correction.rewritten == "I went to the shop to buy milk."
        assert len(correction.fixes) == 2

    def test_a_503_reaches_the_user_as_the_switch_to_flip(self):
        def respond(request):
            payload = json.dumps(
                {"error": "Phrase Check is switched off in Omnia — turn it on"}
            ).encode("utf-8")
            request.send_response(503)
            request.send_header("Content-Type", "application/json")
            request.send_header("Content-Length", str(len(payload)))
            request.end_headers()
            request.wfile.write(payload)

        server = self._serving(respond)
        try:
            with pytest.raises(CheckError, match="switched off"):
                CheckClient(f"http://127.0.0.1:{server.server_port}").check("x")
        finally:
            server.shutdown()

    def test_a_dead_service_says_anki_is_not_running(self):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            dead = probe.getsockname()[1]

        with pytest.raises(CheckError, match="Is Anki running"):
            CheckClient(f"http://127.0.0.1:{dead}").check("x")


class TestSaving:
    def test_it_posts_the_phrase_and_the_register(self):
        # The PHRASE, not the correction: omnia looks it up again and builds the note itself,
        # which keeps note content out of this process's hands.
        seen: list[dict] = []
        client = CheckClient(
            "http://127.0.0.1:8766",
            transport=lambda url, body, headers: seen.append({"url": url, "body": body})
            or {"summary": "Saved."},
        )

        client.save("I have went.", SPOKEN)

        assert seen[0]["url"] == "http://127.0.0.1:8766/check/save"
        # The client names itself: each clipper saves to its own deck and note type in omnia.
        assert seen[0]["body"] == {
            "text": "I have went.",
            "mode": "spoken",
            "client": "desktop_clipper",
        }
        assert "fixes" not in seen[0]["body"]

    def test_an_unknown_register_is_sent_empty(self):
        seen: list[dict] = []
        CheckClient(
            "http://h:1",
            transport=lambda url, body, headers: seen.append(body) or {"summary": "x"},
        ).save("x", "shouted")

        assert seen[0]["mode"] == ""

    def test_an_empty_phrase_never_leaves_the_app(self):
        asked: list[str] = []
        client = CheckClient(
            "http://h:1", transport=lambda url, body, headers: asked.append(url) or {}
        )

        with pytest.raises(CheckError, match="nothing selected"):
            client.save("   ")
        assert asked == []

    def test_a_note_id_that_is_not_a_number_does_not_fail_the_save(self):
        """Because by this point omnia has already written the note.

        A bare ``int()`` raised ``ValueError`` here, which ``LookupService.save``'s broad except
        reported as "The save failed unexpectedly." — contradicting the signal's own contract
        ("The note was NOT written") and inviting a second press over a note that exists.
        Nothing reads this field.
        """
        client = CheckClient(
            "http://h:1",
            transport=lambda *a: {"note_id": "not-a-number", "summary": "Saved."},
        )

        result = client.save("x", SPOKEN)

        assert result.note_id == 0
        assert result.summary == "Saved."

    def test_the_summary_comes_back(self):
        # omnia's own sentence, shown as-is: it names the deck and says when the note type had
        # to be renamed, which is the one thing about a save nobody can see for themselves.
        client = CheckClient(
            "http://h:1",
            transport=lambda *a: {
                "note_id": 7,
                "deck": "Omnia::Phrase Check",
                "note_type": "Omnia Phrase Check",
                "renamed": True,
                "summary": "Saved to Omnia::Phrase Check. The note type name you chose…",
            },
        )

        result = client.save("x")

        assert result.note_id == 7
        assert result.deck == "Omnia::Phrase Check"
        assert result.renamed is True
        assert result.summary.startswith("Saved to")

    def test_a_payload_with_no_summary_still_says_something(self):
        result = CheckClient("http://h:1", transport=lambda *a: {}).save("x")

        assert result.summary == "Saved to Anki."

    def test_an_answer_that_is_not_an_object_is_refused(self):
        client = CheckClient("http://h:1", transport=lambda *a: ["nope"])

        with pytest.raises(CheckError, match="unexpected"):
            client.save("x")
