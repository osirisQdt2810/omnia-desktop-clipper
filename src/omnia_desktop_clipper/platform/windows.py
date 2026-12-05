"""Windows: Win32 (through ``ctypes``) answers which app is in front; settings live in APPDATA.

``ctypes`` rather than a dependency: the clipper vendors nothing on Windows for this, and every
call here needs only rights an ordinary user process has over other ordinary user processes.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path, PureWindowsPath

from .desktop import Desktop

_APP_DIR = "OmniaDesktopClipper"

# Win32: the least privilege that still lets QueryFullProcessImageNameW name another
# ordinary user process. Asking for more would fail against processes we are entitled to read.
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


class WindowsDesktop(Desktop):
    """The desktop as Win32 describes it (``ctypes.windll``, imported lazily)."""

    def _config_dir(self, environ: Mapping[str, str], home: Path) -> Path:
        appdata = environ.get("APPDATA")
        root = Path(appdata) if appdata else home / "AppData" / "Roaming"
        return root / _APP_DIR

    def frontmost_pid(self) -> int | None:
        """The pid of the process owning the foreground window, or ``None``."""
        return self._foreground_pid() or None

    def frontmost_app_id(self) -> str:
        """The foreground process's **image name** (``chrome.exe``), or ``""``.

        A bundle id is a macOS concept; Windows has no equivalent, so the frontmost app is
        identified by the image name of its process instead. Windows returned ``""``
        unconditionally until this was written, which silently disabled the whole browser
        hand-off there: every app looked unrecognised, the desktop "+" never stood aside, and a
        double-click in Chrome raised two "+" buttons once the capture worked at all.
        """
        return self._frontmost_process_name()

    @staticmethod
    def _foreground_pid() -> int:
        """The pid owning the foreground window, or 0.

        Split out because two callers need it: the process NAME (to tell a browser apart from
        everything else) and the PDF lookup (which asks WMI for that process's command line). One
        definition means they can never disagree about which window "frontmost" refers to.
        """
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.windll.user32
            user32.GetForegroundWindow.restype = wintypes.HWND
            user32.GetForegroundWindow.argtypes = []
            user32.GetWindowThreadProcessId.restype = wintypes.DWORD
            user32.GetWindowThreadProcessId.argtypes = [
                wintypes.HWND,
                ctypes.POINTER(wintypes.DWORD),
            ]
            hwnd = user32.GetForegroundWindow()
            if not hwnd:
                return 0
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            return int(pid.value)
        except Exception:  # identifying the app is a convenience, never a failure
            return 0

    def _frontmost_process_name(self) -> str:
        """The image name of the process owning the foreground window (``""`` on any failure).

        Uses ``ctypes`` rather than a dependency: the clipper vendors nothing on Windows for this,
        and ``QueryFullProcessImageNameW`` needs only ``PROCESS_QUERY_LIMITED_INFORMATION``, which
        an ordinary user process is granted for other ordinary user processes. An elevated
        foreground app therefore comes back ``""`` — treated as "not a browser", which keeps the
        "+" working there rather than silently disabling it.
        """
        try:
            import ctypes
            from ctypes import wintypes

            kernel32 = ctypes.windll.kernel32
            # Declare the signatures. Without them ctypes assumes ``c_int``, which TRUNCATES a
            # 64-bit HANDLE and sign-extends it back; Windows keeps these values 32-bit-significant
            # so it happens to work, and that is exactly the kind of thing that stops happening to
            # work on someone else's machine.
            kernel32.OpenProcess.restype = wintypes.HANDLE
            kernel32.OpenProcess.argtypes = [
                wintypes.DWORD,
                wintypes.BOOL,
                wintypes.DWORD,
            ]
            kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
            kernel32.QueryFullProcessImageNameW.argtypes = [
                wintypes.HANDLE,
                wintypes.DWORD,
                wintypes.LPWSTR,
                ctypes.POINTER(wintypes.DWORD),
            ]
            kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
            pid = self._foreground_pid()
            if not pid:
                return ""
            handle = kernel32.OpenProcess(
                _PROCESS_QUERY_LIMITED_INFORMATION, False, pid
            )
            if not handle:
                return ""
            try:
                # 32768, not MAX_PATH. A browser installed under a long path overflows a 260-char
                # buffer, QueryFullProcessImageNameW fails with ERROR_INSUFFICIENT_BUFFER, and this
                # returns "" -- which is read as "not a browser", bringing back the two-"+"
                # collision for exactly the users with the longest install paths.
                size = wintypes.DWORD(32768)
                buffer = ctypes.create_unicode_buffer(size.value)
                if not kernel32.QueryFullProcessImageNameW(
                    handle, 0, buffer, ctypes.byref(size)
                ):
                    return ""
                # PureWindowsPath, not Path: this is a WINDOWS path string, and Path applies the
                # RUNNING host's rules -- on POSIX a backslash is an ordinary character, so the
                # whole thing comes back as one component. The distinction is invisible in
                # production (this branch only runs on Windows) and immediately visible to a test
                # suite that runs on macOS too.
                return PureWindowsPath(buffer.value).name.lower()
            finally:
                kernel32.CloseHandle(handle)
        except Exception:  # identifying the app is a convenience, never a failure
            return ""
