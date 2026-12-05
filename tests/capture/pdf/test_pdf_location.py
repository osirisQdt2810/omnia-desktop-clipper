"""Tests for reading which PDF and which page a viewer is showing (pure string parsing)."""

from __future__ import annotations

import pytest

from omnia_desktop_clipper.capture.pdf import (
    is_pdf,
    parse_page_number,
    path_from_document_url,
)


class TestParsePageNumber:
    @pytest.mark.parametrize(
        "title,expected",
        [
            ("report.pdf - Page 57 of 90", 57),
            ("report.pdf — Page 1 of 3", 1),
            ("thesis.pdf 12 / 200", 12),
            ("no page here.pdf", None),
            ("", None),
        ],
    )
    def test_reads_the_page_the_reader_is_on(self, title, expected):
        assert parse_page_number(title) == expected

    def test_page_zero_is_rejected(self):
        assert parse_page_number("x 0 of 9") is None


class TestPathFromDocumentUrl:
    def test_file_url_becomes_a_path(self):
        assert path_from_document_url("file:///Users/me/a.pdf") == "/Users/me/a.pdf"

    def test_percent_escapes_are_decoded(self):
        assert (
            path_from_document_url("file:///Users/me/my%20file.pdf")
            == "/Users/me/my file.pdf"
        )

    def test_remote_documents_are_refused(self):
        # Not ours to fetch, and reading one would be a surprise network call.
        assert path_from_document_url("https://example.com/a.pdf") == ""

    def test_blank(self):
        assert path_from_document_url("") == ""
        assert path_from_document_url("   ") == ""


class TestIsPdf:
    def test_detects_pdfs_case_insensitively(self):
        assert is_pdf("/a/b.pdf") and is_pdf("/a/B.PDF")

    def test_other_documents_are_not_pdfs(self):
        assert not is_pdf("/a/b.txt")
        assert not is_pdf("")
