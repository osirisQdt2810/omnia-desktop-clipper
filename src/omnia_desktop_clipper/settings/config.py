"""The configuration model: every user-editable setting, with its default.

Pure module: no PyQt6/pynput imports, so it unit-tests headless. Building a :class:`Config` from
a parsed file is defensive — unknown keys are ignored, missing keys fall back to defaults, and
``field_map`` is deep-merged over the defaults (mirroring the web clipper's partial-map
behaviour). Reading and writing the file is :class:`~.config_file.ConfigFile`'s job.
"""

from __future__ import annotations

import sys
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field

from ..lookup.translation import DEFAULT_TARGET

# The tag the Omnia add-on's IntegrationGateway keys on to auto-generate a note.
_AUTOGEN_TAG = "omnia-autogen"


def default_hotkey(platform_name: str | None = None) -> str:
    """Return the default global-hotkey string for the given platform.

    Args:
        platform_name: A ``sys.platform`` override (for tests). Defaults to the
            running platform.

    Returns:
        A ``pynput``-style hotkey string (``<cmd>+<shift>+a`` on macOS,
        ``<ctrl>+<shift>+a`` elsewhere).
    """
    platform_name = sys.platform if platform_name is None else platform_name
    if platform_name == "darwin":
        return "<cmd>+<shift>+a"
    return "<ctrl>+<shift>+a"


def default_ocr_hotkey(platform_name: str | None = None) -> str:
    """Return the default global-hotkey string for the OCR (screen-region) capture.

    Args:
        platform_name: A ``sys.platform`` override (for tests). Defaults to the
            running platform.

    Returns:
        A ``pynput``-style hotkey (``<cmd>+<shift>+o`` on macOS, else ``<ctrl>+<shift>+o``).
    """
    platform_name = sys.platform if platform_name is None else platform_name
    if platform_name == "darwin":
        return "<cmd>+<shift>+o"
    return "<ctrl>+<shift>+o"


def _default_field_map() -> dict[str, str]:
    """Return the default capture-key -> Anki-field-name mapping."""
    return {"word": "Front", "context": "Back"}


def _as_str(value: object, default: str) -> str:
    """Return ``value`` if it is a string, else ``default``."""
    return value if isinstance(value, str) else default


def _as_bool(value: object, default: bool) -> bool:
    """Return ``value`` if it is a bool, else ``default``."""
    return value if isinstance(value, bool) else default


@dataclass
class Config:
    """User-editable settings for the desktop clipper.

    ``field_map`` maps a capture key (``"word"`` / ``"context"``) to the Anki
    note-field name it should fill. The default ``source_tag`` is
    ``omnia-desktop-clipper`` — the Omnia add-on ships a matching integration so
    it recognises the note and auto-generates it (like the web clipper). ``hotkey``
    triggers the clipboard capture; ``ocr_hotkey`` triggers the screen-region OCR
    capture.
    """

    ankiconnect_url: str = "http://127.0.0.1:8765"
    api_key: str = ""
    deck_name: str = "Omnia Capture"
    model_name: str = "Basic"
    field_map: dict[str, str] = field(default_factory=_default_field_map)
    source_tag: str = "omnia-desktop-clipper"
    autogen: bool = True
    hotkey: str = field(default_factory=default_hotkey)
    ocr_hotkey: str = field(default_factory=default_ocr_hotkey)
    # Show a floating "+" near the cursor on a double-click / drag-select in any app; clicking it
    # runs the same capture as the hotkey. A global mouse hook (needs Input Monitoring on macOS).
    plus_overlay: bool = True
    # Master on/off switch. When off, NOTHING captures — the hotkeys and the "+" mouse hook are
    # stopped and the tray/capture actions no-op. Toggle it in Settings or the tray menu.
    enabled: bool = True
    # Show a magnifier next to the "+" that looks the word up in the Anki collection. The search
    # itself is served by the omnia add-on's "Word Lookup" plugin (which owns which note types are
    # searchable and which fields are worth showing); this URL is where that plugin listens.
    lookup_enabled: bool = True
    lookup_url: str = "http://127.0.0.1:8766"
    # The language the Translate button translates into, by its English name. Usually one of
    # ``lookup.translation.TARGET_LANGUAGES``; any other name is kept and sent as it is.
    translate_into: str = DEFAULT_TARGET
    # Add the captured note straight away instead of opening the confirm popup. ON by default:
    # the capture gesture (a hotkey, or clicking the "+") is already a deliberate act, so a
    # dialog whose only content is what you just selected asks you to confirm a decision you
    # have made. Turn it OFF to get the popup back — worth it while tuning the field map, or
    # when capturing from a source whose accessibility text needs an edit before it is useful.
    auto_add: bool = True
    # In a browser the Omnia WEB clipper reads the page's DOM, which yields a better context than
    # this app's accessibility route can (it gets the exact sentence AND the whole paragraph, plus
    # the page URL/title). Running both also puts two "+" buttons on screen. So the desktop "+"
    # stands aside inside browsers by default and the web clipper handles them.
    skip_in_browsers: bool = True

    def tags(self) -> list[str]:
        """Return the note tags: the source tag + ``omnia-autogen`` if enabled."""
        tags = [self.source_tag]
        if self.autogen and _AUTOGEN_TAG not in tags:
            tags.append(_AUTOGEN_TAG)
        return tags

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-serialisable dict of this config."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> Config:
        """Build a config from a (possibly partial) mapping, merged over defaults.

        Args:
            data: A mapping parsed from JSON. Unknown keys are ignored; missing
                keys use the dataclass defaults; ``field_map`` is deep-merged.

        Every field is listed below BY HAND. A new option added to the dataclass but not
        here loads as its default forever — the setting appears to save and then does not,
        with nothing to explain it. Add both, and a round-trip test that would notice.

        Returns:
            A fully-populated :class:`Config`.
        """
        base = cls()
        merged_field_map = dict(base.field_map)
        raw_field_map = data.get("field_map")
        if isinstance(raw_field_map, Mapping):
            for key, value in raw_field_map.items():
                if isinstance(key, str) and isinstance(value, str):
                    merged_field_map[key] = value
        return cls(
            ankiconnect_url=_as_str(data.get("ankiconnect_url"), base.ankiconnect_url),
            api_key=_as_str(data.get("api_key"), base.api_key),
            deck_name=_as_str(data.get("deck_name"), base.deck_name),
            model_name=_as_str(data.get("model_name"), base.model_name),
            field_map=merged_field_map,
            source_tag=_as_str(data.get("source_tag"), base.source_tag),
            autogen=_as_bool(data.get("autogen"), base.autogen),
            hotkey=_as_str(data.get("hotkey"), base.hotkey),
            ocr_hotkey=_as_str(data.get("ocr_hotkey"), base.ocr_hotkey),
            auto_add=_as_bool(data.get("auto_add"), base.auto_add),
            plus_overlay=_as_bool(data.get("plus_overlay"), base.plus_overlay),
            enabled=_as_bool(data.get("enabled"), base.enabled),
            lookup_enabled=_as_bool(data.get("lookup_enabled"), base.lookup_enabled),
            lookup_url=_as_str(data.get("lookup_url"), base.lookup_url),
            translate_into=_as_str(data.get("translate_into"), "").strip()
            or base.translate_into,
            skip_in_browsers=_as_bool(
                data.get("skip_in_browsers"), base.skip_in_browsers
            ),
        )
