"""The languages a selection can be translated into, by their English names.

The names are what omnia expects on the wire and what the user reads in both pickers (Settings
and the translation panel), so there is one list.
"""

from __future__ import annotations

TARGET_LANGUAGES = (
    "Vietnamese",
    "English",
    "Chinese",
    "Japanese",
    "Korean",
    "French",
    "German",
    "Spanish",
    "Portuguese",
    "Italian",
    "Russian",
    "Thai",
    "Indonesian",
)

DEFAULT_TARGET = "Vietnamese"


def target_choices(current: str) -> tuple[str, ...]:
    """The languages to offer while ``current`` is chosen.

    A ``current`` that is not in the list (written into ``config.json`` by hand) is offered
    first rather than dropped, so a picker never shows a language other than the one in use.
    """
    if not current or current in TARGET_LANGUAGES:
        return TARGET_LANGUAGES
    return (current, *TARGET_LANGUAGES)
