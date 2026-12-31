"""Translate a selection into the language chosen in Settings.

:class:`TranslateClient` is the transport (``/translate``); :class:`Translation` is omnia's
answer; :mod:`.languages` is the list of languages to pick from; :class:`TranslationState` is
what the translation panel is showing, held with no Qt in it.
"""

from __future__ import annotations

from .languages import DEFAULT_TARGET, TARGET_LANGUAGES, target_choices
from .translate_client import TranslateClient, TranslateError, error_message
from .translation import Translation, to_translation
from .translation_state import TranslationState

__all__ = [
    "DEFAULT_TARGET",
    "TARGET_LANGUAGES",
    "TranslateClient",
    "TranslateError",
    "Translation",
    "TranslationState",
    "error_message",
    "target_choices",
    "to_translation",
]
