"""Tests for ``PanelRequest``: only the latest request's answer is wanted."""

from __future__ import annotations

from omnia_desktop_clipper.lookup.panel_request import PanelRequest


class TestWhichAnswerIsWanted:
    def test_a_new_request_supersedes_the_one_before_even_for_the_same_text(self):
        request = PanelRequest()
        slow = request.begin("Hello.")
        latest = request.begin("Hello.")

        assert not request.is_wanted(slow)
        assert request.is_wanted(latest)

    def test_an_abandoned_request_is_not_wanted(self):
        request = PanelRequest()
        ticket = request.begin("Hello.")

        request.abandon()

        assert not request.is_wanted(ticket)

    def test_a_new_request_clears_the_last_error(self):
        request = PanelRequest(error="It failed.")

        request.begin("Hello.")

        assert request.error == "" and request.phrase == "Hello."
