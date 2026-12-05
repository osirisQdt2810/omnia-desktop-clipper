"""Tests for the desktop seam: each OS resolves its own configuration directory."""

from __future__ import annotations

from omnia_desktop_clipper.platform import Desktop


class TestConfigDir:
    """``Desktop.config_dir`` resolves the correct per-OS location."""

    def test_macos_dir(self, tmp_path) -> None:
        result = Desktop.for_platform("darwin").config_dir({}, home=tmp_path)
        expected = tmp_path / "Library" / "Application Support" / "OmniaDesktopClipper"
        assert result == expected

    def test_windows_dir_uses_appdata(self, tmp_path) -> None:
        appdata = tmp_path / "AppData" / "Roaming"
        result = Desktop.for_platform("win32").config_dir(
            {"APPDATA": str(appdata)}, home=tmp_path
        )
        assert result == appdata / "OmniaDesktopClipper"

    def test_windows_dir_without_appdata_falls_back(self, tmp_path) -> None:
        result = Desktop.for_platform("win32").config_dir({}, home=tmp_path)
        assert result == tmp_path / "AppData" / "Roaming" / "OmniaDesktopClipper"

    def test_linux_dir_honours_xdg(self, tmp_path) -> None:
        xdg = tmp_path / "xdg-config"
        result = Desktop.for_platform("linux").config_dir(
            {"XDG_CONFIG_HOME": str(xdg)}, home=tmp_path
        )
        assert result == xdg / "omnia-desktop-clipper"

    def test_linux_dir_defaults_to_dot_config(self, tmp_path) -> None:
        result = Desktop.for_platform("linux").config_dir({}, home=tmp_path)
        assert result == tmp_path / ".config" / "omnia-desktop-clipper"
