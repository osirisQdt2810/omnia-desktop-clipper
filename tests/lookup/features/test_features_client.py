"""Tests for asking omnia which buttons this clipper shows (``GET /features``).

With an injected transport, and once over a real loopback socket for the failure that matters
most: an omnia without the route.
"""

from __future__ import annotations

import http.client
import json
import threading
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from omnia_desktop_clipper.lookup.features import ClipperFeatures, FeaturesClient

_ALL_ON = ClipperFeatures(lookup=True, add_note=True, regenerate=True, fix_phrase=True)


class TestReadingTheAnswer:
    def test_the_switches_omnia_serves_are_the_ones_shown(self):
        seen: list[str] = []
        client = FeaturesClient(
            "http://127.0.0.1:8766/",
            transport=lambda url: seen.append(url)
            or {
                "lookup": True,
                "add_note": False,
                "regenerate": False,
                "fix_phrase": True,
            },
        )

        features = client.fetch()

        assert features == ClipperFeatures(
            lookup=True, add_note=False, regenerate=False, fix_phrase=True
        )
        assert seen == ["http://127.0.0.1:8766/features?client=desktop_clipper"]

    def test_a_key_omnia_does_not_send_is_on(self):
        features = FeaturesClient(transport=lambda _url: {"fix_phrase": 0}).fetch()

        assert features == _ALL_ON

    @pytest.mark.parametrize("payload", [None, [], "nope", 3])
    def test_an_answer_of_the_wrong_shape_shows_every_button(self, payload):
        assert FeaturesClient(transport=lambda _url: payload).fetch() == _ALL_ON

    @pytest.mark.parametrize(
        "error",
        [
            urllib.error.URLError("refused"),
            TimeoutError("slow"),
            ConnectionRefusedError(),
            json.JSONDecodeError("bad", "x", 0),
            http.client.IncompleteRead(b"{"),
            RuntimeError("unexpected"),
        ],
    )
    def test_omnia_not_answering_shows_every_button(self, error):
        def transport(_url):
            raise error

        assert FeaturesClient(transport=transport).fetch() == _ALL_ON


class _NoSuchRoute(BaseHTTPRequestHandler):
    """An omnia older than the switches: every unknown path is a 404 with a JSON body."""

    def do_GET(self):
        body = json.dumps({"error": "unknown endpoint"}).encode("utf-8")
        self.send_response(404)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        return


class TestAnOlderOmnia:
    def test_a_404_shows_every_button_as_before(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), _NoSuchRoute)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            port = server.server_address[1]
            features = FeaturesClient(f"http://127.0.0.1:{port}").fetch()
        finally:
            server.shutdown()
            server.server_close()

        assert features == _ALL_ON


class TestTranslate:
    """Newer than the switches, so the other way round: shown only when omnia says so."""

    @pytest.mark.parametrize(
        ("payload", "shown"),
        [
            ({"translate": True}, True),
            ({"translate": False}, False),
            ({"translate": 1}, False),
            ({"lookup": True}, False),
        ],
    )
    def test_only_an_explicit_true_shows_it(self, payload, shown):
        assert FeaturesClient(transport=lambda _url: payload).fetch().translate is shown

    def test_omnia_not_answering_hides_it(self):
        def transport(_url):
            raise urllib.error.URLError("refused")

        assert FeaturesClient(transport=transport).fetch().translate is False
