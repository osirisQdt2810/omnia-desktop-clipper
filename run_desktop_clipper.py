"""Launch the Omnia Desktop Clipper from a checkout, and PyInstaller's entry point.

The package lives in ``src/`` (the src layout), so from a checkout it is not importable until
that folder is on ``sys.path``; this launcher puts it there, then calls the package's
``main()``. ``python run_desktop_clipper.py`` therefore runs the app on every OS without
installing it, and ``run.command`` (the macOS double-click launcher) uses it too.

PyInstaller freezes a script (not a ``-m`` module), so it freezes this one; ``build.py`` passes
``--paths src`` so its analysis finds the package. In the frozen app ``src/`` does not exist and
the path is not added — the package is already bundled.
"""

import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parent / "src"
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from omnia_desktop_clipper.__main__ import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
