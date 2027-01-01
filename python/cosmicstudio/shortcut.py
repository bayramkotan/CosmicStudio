"""Create or remove a CosmicStudio shortcut (application menu and desktop).

Standard library only, so `cosmo shortcut` works even where Qt cannot start.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List

NAME = "CosmicStudio"
ASSETS = Path(__file__).parent / "assets"


def _command() -> List[str]:
    """The interpreter that has this package, so PATH does not matter."""
    exe = sys.executable
    if os.name == "nt":
        w = Path(exe).with_name("pythonw.exe")
        exe = str(w) if w.exists() else exe
    return [exe, "-m", "cosmicstudio.gui"]


def _desktop_dir() -> Path:
    if sys.platform.startswith("linux") and shutil.which("xdg-user-dir"):
        out = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True).stdout.strip()
        if out and Path(out) != Path.home():
            return Path(out)
    return Path.home() / "Desktop"


def _linux_paths():
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return data / "applications" / "cosmicstudio.desktop", data / "icons" / "hicolor" / "256x256" / "apps" / "cosmicstudio.png"


def _quote(arg: str) -> str:
    for c in '\\"`$':
        arg = arg.replace(c, "\\" + c)
    return '"' + arg.replace("%", "%%") + '"'


def _create_linux() -> List[Path]:
    entry, icon = _linux_paths()
    icon.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ASSETS / "icon.png", icon)
    text = "\n".join([
        "[Desktop Entry]", "Type=Application", f"Name={NAME}", "GenericName=Stellar evolution",
        "GenericName[tr]=Yıldız evrimi", "Comment=Watch a star live and die", "Comment[tr]=Bir yıldızın doğumunu ve sonunu izle",
        "Exec=" + " ".join(_quote(a) for a in _command()), f"Icon={icon}", "Terminal=false",
        "Categories=Education;Science;Astronomy;", "StartupWMClass=cosmicstudio", ""])
    made = []
    targets = [entry]
    desk = _desktop_dir()
    if desk.is_dir():
        targets.append(desk / "CosmicStudio.desktop")
    for t in targets:
        t.parent.mkdir(parents=True, exist_ok=True)
        t.write_text(text, encoding="utf-8")
        t.chmod(0o755)
        made.append(t)
    if len(made) > 1 and shutil.which("gio"):  # GNOME asks for trust before launching from the desktop
        subprocess.run(["gio", "set", str(made[1]), "metadata::trusted", "true"], capture_output=True)
    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", str(entry.parent)], capture_output=True)
    return made


def _windows_targets() -> List[Path]:
    script = "[Environment]::GetFolderPath('Programs'); [Environment]::GetFolderPath('Desktop')"
    out = subprocess.run(["powershell", "-NoProfile", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + script],
                         capture_output=True, encoding="utf-8", check=True).stdout
    return [Path(line.strip()) / f"{NAME}.lnk" for line in out.splitlines() if line.strip()]


def _create_windows() -> List[Path]:
    q = lambda s: "'" + str(s).replace("'", "''") + "'"  # noqa: E731
    exe, *args = _command()
    made = _windows_targets()
    lines = ["$ErrorActionPreference='Stop'", "$w = New-Object -ComObject WScript.Shell"]
    for t in made:
        lines += [f"$s = $w.CreateShortcut({q(t)})", f"$s.TargetPath = {q(exe)}", f"$s.Arguments = {q(' '.join(args))}",
                  f"$s.IconLocation = {q(ASSETS / 'icon.ico')}", f"$s.WorkingDirectory = {q(Path.home())}",
                  "$s.Description = 'Watch a star live and die'", "$s.Save()"]
    subprocess.run(["powershell", "-NoProfile", "-Command", "; ".join(lines)], check=True, capture_output=True)
    return made


def _mac_app() -> Path:
    return Path.home() / "Applications" / f"{NAME}.app"


def _create_mac() -> List[Path]:
    import plistlib
    import shlex

    app = _mac_app()
    (app / "Contents" / "MacOS").mkdir(parents=True, exist_ok=True)
    with open(app / "Contents" / "Info.plist", "wb") as fh:
        plistlib.dump({"CFBundleName": NAME, "CFBundleIdentifier": "tech.kotan.cosmicstudio", "CFBundleExecutable": NAME,
                       "CFBundlePackageType": "APPL", "NSHighResolutionCapable": True}, fh)
    run = app / "Contents" / "MacOS" / NAME
    run.write_text("#!/bin/sh\nexec " + " ".join(shlex.quote(a) for a in _command()) + "\n", encoding="utf-8")
    run.chmod(0o755)
    made = [app]
    link = _desktop_dir() / f"{NAME}.app"
    if link.parent.is_dir() and not link.exists():
        link.symlink_to(app)
        made.append(link)
    return made


def create() -> List[Path]:
    """Create the shortcut; returns the files written."""
    if os.name == "nt":
        return _create_windows()
    if sys.platform == "darwin":
        return _create_mac()
    return _create_linux()


def remove() -> List[Path]:
    """Remove the shortcut; returns the files that were there."""
    if os.name == "nt":
        targets = _windows_targets()
    elif sys.platform == "darwin":
        targets = [_desktop_dir() / f"{NAME}.app", _mac_app()]
    else:
        targets = [*_linux_paths(), _desktop_dir() / "CosmicStudio.desktop"]
    gone = []
    for t in targets:
        if t.is_symlink() or t.is_file():
            t.unlink()
            gone.append(t)
        elif t.is_dir():
            shutil.rmtree(t)
            gone.append(t)
    return gone
