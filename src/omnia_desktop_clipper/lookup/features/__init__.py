"""Which of its buttons this clipper shows, as omnia's Clippers page says.

:class:`ClipperFeatures` holds the four switches; :class:`FeaturesClient` asks omnia for them
(``GET /features``) and answers every button on whenever omnia cannot say.
"""

from __future__ import annotations

from .features_client import ClipperFeatures, FeaturesClient

__all__ = ["ClipperFeatures", "FeaturesClient"]
