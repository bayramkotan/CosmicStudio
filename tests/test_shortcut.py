import sys

import pytest

from cosmicstudio import cli, shortcut


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="writes freedesktop entries")
def test_create_and_remove(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    (tmp_path / "Desktop").mkdir()
    monkeypatch.setattr(shortcut, "_desktop_dir", lambda: tmp_path / "Desktop")
    assert cli.main(["shortcut"]) == 0
    entry = tmp_path / "share" / "applications" / "cosmicstudio.desktop"
    text = entry.read_text(encoding="utf-8")
    assert sys.executable in text and "cosmicstudio.gui" in text
    assert (tmp_path / "Desktop" / "CosmicStudio.desktop").stat().st_mode & 0o100
    assert cli.main(["shortcut", "remove"]) == 0
    assert not entry.exists() and not list((tmp_path / "Desktop").iterdir())
    assert shortcut.remove() == []
    capsys.readouterr()
