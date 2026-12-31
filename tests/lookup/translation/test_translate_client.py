"""Tests for the ``/translate`` client, with an injected transport and over a real socket.

That the request carries the documented body, and that each failure comes out as a sentence
someone can act on — including an omnia too old to have the route.
"""

from __future__ import annotations

import http.server
import json
import socket
import threading
from contextlib import contextmanager

import pytest

from omnia_desktop_clipper.lookup.translation import (
    TranslateClient,
    TranslateError,
    error_message,
)

_ANSWER = {
    "text": "Good morning.",
    "translation": "Chào buổi sáng.",
    "target": "Vietnamese",
    "source": "English",
}


def _client(answer, seen=None):
    def transport(url, body, headers):
        if seen is not None:
            seen.append({"url": url, "body": body, "headers": headers})
        return answer

    return TranslateClient("http://127.0.0.1:8766/", transport=transport)


class TestTheRequest:
    def test_it_posts_the_documented_body(self):
        seen: list[dict] = []

        answer = _client(_ANSWER, seen).translate("  Good morning. ", "French", True)

        assert seen == [
            {
                "url": "http://127.0.0.1:8766/translate",
                "body": {
                    "text": "Good morning.",
                    "target": "French",
                    "client": "desktop_clipper",
                    "refresh": True,
                },
                "headers": {"Content-Type": "application/json"},
            }
        ]
        assert answer.text == "Chào buổi sáng." and answer.source == "English"

    def test_the_language_defaults_to_vietnamese(self):
        seen: list[dict] = []

        _client(_ANSWER, seen).translate("Good morning.")

        assert seen[0]["body"]["target"] == "Vietnamese"
        assert seen[0]["body"]["refresh"] is False

    def test_a_language_that_is_not_listed_is_sent_as_it_is(self):
        seen: list[dict] = []

        _client(_ANSWER, seen).translate("Good morning.", "Swahili")

        assert seen[0]["body"]["target"] == "Swahili"

    def test_an_empty_selection_never_leaves_the_app(self):
        seen: list[dict] = []

        with pytest.raises(TranslateError, match="nothing selected"):
            _client(_ANSWER, seen).translate("   ")
        assert seen == []

    @pytest.mark.parametrize("answer", [["nope"], {}, {"translation": "  "}])
    def test_an_answer_without_a_translation_is_a_failure(self, answer):
        with pytest.raises(TranslateError):
            _client(answer).translate("Good morning.")


class TestHttpFailures:
    def test_the_services_own_sentence_wins(self):
        assert error_message(502, "HTTP 401: invalid key") == "HTTP 401: invalid key"
        assert error_message(400, "Select less text.") == "Select less text."

    def test_a_404_is_an_update_whatever_the_service_called_it(self):
        assert error_message(404, "unknown endpoint").startswith(
            "Update Omnia to translate"
        )

    def test_without_a_sentence_each_code_has_its_own(self):
        assert "switched off" in error_message(503)
        assert "could not translate" in error_message(502)
        assert "418" in error_message(418)


@contextmanager
def _serving(status, body):
    """A loopback omnia answering every POST with ``status`` and ``body``."""

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            # Read before responding: on Windows an unread body wedges the connection.
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            payload = json.dumps(body).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *_args):
            return

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()


class TestAgainstARealServer:
    def test_a_translation_comes_back(self):
        with _serving(200, _ANSWER) as url:
            answer = TranslateClient(url).translate("Good morning.")

        assert answer.text == "Chào buổi sáng."

    @pytest.mark.parametrize(
        ("status", "error", "shown"),
        [
            (404, "unknown endpoint", "Update Omnia to translate"),
            (502, "The model is out of credit.", "The model is out of credit."),
            (503, "Translate is off in Omnia.", "Translate is off in Omnia."),
        ],
    )
    def test_a_refusal_reaches_the_user(self, status, error, shown):
        with (
            _serving(status, {"error": error}) as url,
            pytest.raises(TranslateError, match=shown),
        ):
            TranslateClient(url).translate("Good morning.")

    def test_a_dead_service_says_anki_is_not_running(self):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            dead = probe.getsockname()[1]

        with pytest.raises(TranslateError, match="Is Anki running"):
            TranslateClient(f"http://127.0.0.1:{dead}").translate("Good morning.")
