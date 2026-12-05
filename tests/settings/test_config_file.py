"""Tests for ``ConfigFile``: the save/load round-trip, partial files, and never bricking startup."""

from __future__ import annotations

from omnia_desktop_clipper.settings import Config, ConfigFile


class TestConfigRoundTrip:
    """``save`` then ``load`` preserves values; partial files merge over defaults."""

    def test_save_then_load_preserves_values(self, tmp_path) -> None:
        path = tmp_path / "config.json"
        original = Config(
            ankiconnect_url="http://localhost:9000",
            api_key="secret-key",
            deck_name="My Deck",
            model_name="Omnia Vocabulary",
            field_map={"word": "Word", "context": "Sentence"},
            source_tag="omnia-desktop-clipper",
            autogen=False,
            hotkey="<ctrl>+<alt>+z",
            plus_overlay=False,
            enabled=False,
        )
        ConfigFile(path).save(original)
        assert path.exists()
        assert ConfigFile(path).load() == original

    def test_load_missing_file_returns_defaults(self, tmp_path) -> None:
        assert ConfigFile(tmp_path / "absent.json").load() == Config()

    def test_load_merges_partial_field_map_over_defaults(self, tmp_path) -> None:
        path = tmp_path / "config.json"
        path.write_text('{"field_map": {"context": "Sentence"}}', encoding="utf-8")
        loaded = ConfigFile(path).load()
        assert loaded.field_map == {"word": "Front", "context": "Sentence"}

    def test_load_ignores_unknown_keys(self, tmp_path) -> None:
        path = tmp_path / "config.json"
        path.write_text('{"deck_name": "D", "mystery": 1}', encoding="utf-8")
        loaded = ConfigFile(path).load()
        assert loaded.deck_name == "D"
        assert not hasattr(loaded, "mystery")

    def test_save_creates_parent_directories(self, tmp_path) -> None:
        path = tmp_path / "nested" / "dir" / "config.json"
        ConfigFile(path).save(Config())
        assert path.exists()


class TestConfigRobustness:
    """A corrupt/unreadable config must not brick startup, and saves are atomic."""

    def test_corrupt_json_falls_back_to_defaults(self, tmp_path) -> None:
        path = tmp_path / "config.json"
        path.write_text(
            '{"deck_name": "X", oops', encoding="utf-8"
        )  # truncated / invalid JSON
        assert ConfigFile(path).load() == Config()  # no raise; defaults

    def test_non_utf8_file_falls_back_to_defaults(self, tmp_path) -> None:
        path = tmp_path / "config.json"
        path.write_bytes(b"\xff\xfe\x00bad")  # not valid UTF-8
        assert ConfigFile(path).load() == Config()  # no raise; defaults

    def test_non_object_json_falls_back_to_defaults(self, tmp_path) -> None:
        path = tmp_path / "config.json"
        path.write_text("[1, 2, 3]", encoding="utf-8")
        assert ConfigFile(path).load() == Config()

    def test_save_is_atomic_leaving_no_temp_file(self, tmp_path) -> None:
        path = tmp_path / "config.json"
        ConfigFile(path).save(Config(deck_name="Atomic"))
        assert ConfigFile(path).load().deck_name == "Atomic"
        # The sibling temp file used for the atomic replace must not linger.
        assert list(tmp_path.glob("*.tmp")) == []
