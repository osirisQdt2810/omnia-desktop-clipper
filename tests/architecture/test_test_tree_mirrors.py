"""The test tree mirrors the source tree, so the tests for a module are where you would look.

``tests/<package path>/test_<module>.py`` tests ``omnia_desktop_clipper/<package
path>/<module>.py`` (or the subpackage ``<module>/``). A flat ``tests/`` folder of thirty files
hides which module a test is about and which modules have none; a mirrored one answers both by
looking.

The basenames must also be unique. The test folders are not packages, so pytest imports each
file by its basename, and two ``test_config.py`` files in different folders collide at
collection — an error that names neither the cause nor the fix.

Files written before the tree was mirrored are listed in :data:`_LEGACY` while they wait for
their move. The list may only shrink.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_TESTS = _ROOT / "tests"
_PACKAGE = _ROOT / "omnia_desktop_clipper"
#: Checks the whole tree rather than one module, so it mirrors nothing.
_EXEMPT_DIRS = {"architecture"}

#: Flat test files not yet moved to their mirrored place. Shrink only.
_LEGACY: set[str] = {
    "test_action_overlay.py",
    "test_anki.py",
    "test_anki_fetch.py",
    "test_audio.py",
    "test_browsers.py",
    "test_capture_flow.py",
    "test_check_signals.py",
    "test_config.py",
    "test_correct_panel.py",
    "test_lookup_check.py",
    "test_lookup_client.py",
    "test_lookup_generate.py",
    "test_lookup_guard.py",
    "test_lookup_regeneration.py",
    "test_lookup_signals.py",
    "test_pill_geometry.py",
    "test_platform.py",
    # The other way round: its source is still the flat ui/lookup_panel.py.
    "ui/lookup_panel/test_lookup_panel.py",
}


def _test_files() -> list[Path]:
    return sorted(
        p
        for p in _TESTS.rglob("test_*.py")
        if "__pycache__" not in p.parts
        and p.relative_to(_TESTS).parts[0] not in _EXEMPT_DIRS
    )


def _subject(test_file: Path) -> Path:
    """Where the module under test would live."""
    relative = test_file.relative_to(_TESTS)
    return _PACKAGE.joinpath(*relative.parent.parts) / relative.stem[len("test_") :]


class TestTheTestTreeMirrorsTheSource:
    def test_every_test_file_names_a_source_module(self) -> None:
        orphans = [
            f"{path.relative_to(_ROOT)} (no {_subject(path).relative_to(_ROOT)}.py)"
            for path in _test_files()
            if path.relative_to(_TESTS).as_posix() not in _LEGACY
            and not _subject(path).with_suffix(".py").is_file()
            and not (_subject(path) / "__init__.py").is_file()
        ]

        assert not orphans, "test files that mirror no source module:\n" + "\n".join(
            orphans
        )

    def test_test_file_basenames_are_unique(self) -> None:
        counts = Counter(path.name for path in _TESTS.rglob("test_*.py"))

        assert not [name for name, n in counts.items() if n > 1], counts.most_common(3)

    def test_the_legacy_list_only_shrinks(self) -> None:
        moved = [name for name in _LEGACY if not (_TESTS / name).is_file()]

        assert not moved, f"no longer in tests/: delete from _LEGACY: {moved}"
