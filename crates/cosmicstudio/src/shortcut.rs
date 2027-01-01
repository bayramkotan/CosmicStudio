//! `cosmo shortcut`: an icon that opens the interactive shell in a terminal.

use std::fs;
use std::path::PathBuf;
use std::process::Command;

#[cfg(not(windows))]
fn home() -> Result<PathBuf, String> {
    std::env::var_os("HOME").map(PathBuf::from).ok_or_else(|| "HOME is not set".to_string())
}

#[cfg(windows)]
fn powershell(script: &str) -> Result<String, String> {
    let out = Command::new("powershell")
        .args(["-NoProfile", "-Command", &format!("$ErrorActionPreference='Stop'; [Console]::OutputEncoding=[Text.Encoding]::UTF8; {script}")])
        .output()
        .map_err(|e| e.to_string())?;
    if !out.status.success() {
        return Err(String::from_utf8_lossy(&out.stderr).trim().to_string());
    }
    Ok(String::from_utf8_lossy(&out.stdout).into_owned())
}

#[cfg(windows)]
fn targets() -> Result<Vec<PathBuf>, String> {
    let dirs = powershell("[Environment]::GetFolderPath('Programs'); [Environment]::GetFolderPath('Desktop')")?;
    Ok(dirs.lines().map(str::trim).filter(|l| !l.is_empty()).map(|d| PathBuf::from(d).join("CosmicStudio shell.lnk")).collect())
}

#[cfg(target_os = "macos")]
fn targets() -> Result<Vec<PathBuf>, String> {
    Ok(vec![home()?.join("Desktop/CosmicStudio shell.command")])
}

#[cfg(all(unix, not(target_os = "macos")))]
fn targets() -> Result<Vec<PathBuf>, String> {
    let home = home()?;
    let data = std::env::var_os("XDG_DATA_HOME").map(PathBuf::from).unwrap_or_else(|| home.join(".local/share"));
    let desk = Command::new("xdg-user-dir").arg("DESKTOP").output().ok();
    let desk = desk.map(|o| PathBuf::from(String::from_utf8_lossy(&o.stdout).trim())).filter(|d| d.is_dir() && *d != home);
    let mut t = vec![data.join("applications/cosmicstudio-shell.desktop")];
    let desk = desk.unwrap_or_else(|| home.join("Desktop"));
    if desk.is_dir() {
        t.push(desk.join("cosmicstudio-shell.desktop"));
    }
    Ok(t)
}

pub fn create() -> Result<Vec<PathBuf>, String> {
    let exe = std::env::current_exe().map_err(|e| e.to_string())?;
    let exe = exe.to_string_lossy();
    let t = targets()?;
    #[cfg(windows)]
    for f in &t {
        let q = |s: &str| format!("'{}'", s.replace('\'', "''"));
        powershell(&format!(
            "$s=(New-Object -ComObject WScript.Shell).CreateShortcut({}); $s.TargetPath={}; $s.Arguments='shell'; $s.Save()",
            q(&f.to_string_lossy()),
            q(&exe)
        ))?;
    }
    #[cfg(unix)]
    for f in &t {
        use std::os::unix::fs::PermissionsExt;
        let text = if cfg!(target_os = "macos") {
            format!("#!/bin/sh\nexec '{}' shell\n", exe.replace('\'', "'\\''"))
        } else {
            let cmd = exe.replace('\\', "\\\\").replace('"', "\\\"").replace('`', "\\`").replace('$', "\\$").replace('%', "%%");
            format!(
                "[Desktop Entry]\nType=Application\nName=CosmicStudio shell\nComment=Stellar evolution in the terminal\n\
                 Comment[tr]=Terminalde yıldız evrimi\nExec=\"{cmd}\" shell\nIcon=applications-science\nTerminal=true\n\
                 Categories=Education;Science;Astronomy;\n"
            )
        };
        if let Some(d) = f.parent() {
            fs::create_dir_all(d).map_err(|e| e.to_string())?;
        }
        fs::write(f, text).map_err(|e| format!("{}: {e}", f.display()))?;
        fs::set_permissions(f, fs::Permissions::from_mode(0o755)).map_err(|e| e.to_string())?;
    }
    Ok(t)
}

pub fn remove() -> Result<Vec<PathBuf>, String> {
    let mut gone = Vec::new();
    for f in targets()? {
        if f.exists() {
            fs::remove_file(&f).map_err(|e| format!("{}: {e}", f.display()))?;
            gone.push(f);
        }
    }
    Ok(gone)
}
