"""Word lookup, regeneration, phrase checking and translation — asking omnia, never deciding.

Four routes to the same loopback service in the Anki add-on, one subpackage each:
:mod:`.search` (is this word in my collection?), :mod:`.regeneration` (fill this note's fields
with Smart Notes), :mod:`.phrase_check` (what is wrong with this phrase?) and
:mod:`.translation` (what does this say in my language?); :mod:`.features` asks which of those
buttons omnia shows for this app. :mod:`.http` is the POST transport they share;
:class:`GenerationGuard` decides which late answers are still wanted, and
:class:`~.panel_request.PanelRequest` which one a panel is waiting for; :class:`LookupService` runs every request off the Qt main thread and delivers the answer
back on it through queued signals.

All the *decisions* (searchable note types, field triage, ranking, what may be generated, what
counts as a mistake) live in the omnia add-on — this package only asks and renders.
:class:`LookupService` needs ``QtCore`` and is handed out lazily, so the clients import without
Qt.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..lazy_exports import LazyExports
from .generation_guard import GenerationGuard

if TYPE_CHECKING:
    from .service import LookupService

__getattr__ = LazyExports(__name__, {"LookupService": ".service"})

__all__ = ["GenerationGuard", "LookupService"]
