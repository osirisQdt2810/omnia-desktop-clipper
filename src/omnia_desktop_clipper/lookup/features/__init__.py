"""Which of its buttons this clipper shows, as omnia's Clippers page says.

:class:`ClipperFeatures` holds the switches; :class:`FeaturesClient` asks omnia for them
(``GET /features``) and answers with the defaults whenever omnia cannot say: every
button except Translate, which shows only when omnia says it can translate.
"""

from __future__ import annotations

from .features_client import ClipperFeatures, FeaturesClient

__all__ = ["ClipperFeatures", "FeaturesClient"]
