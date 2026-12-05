"""Ask omnia whether a word is already in the user's collection, and what its notes hold.

:class:`LookupClient` is the read-only transport (``/lookup`` and ``/media``); the views are the
display-ready dataclasses it returns. omnia decides what is searchable, which fields are worth
showing and how hits rank — this package only asks and hands the answer on.
"""

from __future__ import annotations

from .lookup_client import CLIENT_NAME, LookupClient, LookupUnavailableError
from .views import LookupCardView, LookupFieldView, LookupView

__all__ = [
    "CLIENT_NAME",
    "LookupCardView",
    "LookupClient",
    "LookupFieldView",
    "LookupUnavailableError",
    "LookupView",
]
