"""Tests for the languages a selection can be translated into."""

from __future__ import annotations

from omnia_desktop_clipper.lookup.translation import (
    DEFAULT_TARGET,
    TARGET_LANGUAGES,
    target_choices,
)


def test_there_are_thirteen_and_the_default_is_one_of_them():
    assert len(TARGET_LANGUAGES) == len(set(TARGET_LANGUAGES)) == 13
    assert DEFAULT_TARGET == "Vietnamese"
    assert DEFAULT_TARGET in TARGET_LANGUAGES


def test_a_listed_language_adds_nothing_to_the_choices():
    assert target_choices("Korean") == TARGET_LANGUAGES


def test_a_language_that_is_not_listed_is_offered_too():
    assert target_choices("Swahili") == ("Swahili", *TARGET_LANGUAGES)
