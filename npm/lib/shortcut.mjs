// `cosmo shortcut`: an icon that opens the interactive shell in a terminal.
import { execFileSync } from "node:child_process";
import { chmodSync, existsSync, mkdirSync, rmSync, statSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const script = fileURLToPath(new URL("../bin/cosmo.mjs", import.meta.url));
const isDir = (d) => existsSync(d) && statSync(d).isDirectory();
const ps = (s) =>
  execFileSync("powershell", ["-NoProfile", "-Command", `$ErrorActionPreference='Stop'; [Console]::OutputEncoding=[Text.Encoding]::UTF8; ${s}`], { encoding: "utf8" });

function targets() {
  if (process.platform === "win32") {
    return ps("[Environment]::GetFolderPath('Programs'); [Environment]::GetFolderPath('Desktop')")
      .split(/\r?\n/).filter((d) => d.trim()).map((d) => join(d.trim(), "CosmicStudio shell (npm).lnk"));
  }
  if (process.platform === "darwin") return [join(homedir(), "Desktop", "CosmicStudio shell (npm).command")];
  const data = process.env.XDG_DATA_HOME || join(homedir(), ".local", "share");
  let desk = join(homedir(), "Desktop");
  try {
    const d = execFileSync("xdg-user-dir", ["DESKTOP"], { encoding: "utf8" }).trim();
    if (isDir(d) && d !== homedir()) desk = d;
  } catch {
    // xdg-user-dir is not installed: ~/Desktop stands
  }
  const t = [join(data, "applications", "cosmicstudio-npm.desktop")];
  if (isDir(desk)) t.push(join(desk, "cosmicstudio-npm.desktop"));
  return t;
}

export function create() {
  const files = targets();
  for (const f of files) {
    if (process.platform === "win32") {
      const q = (s) => `'${s.replaceAll("'", "''")}'`;
      ps(`$s=(New-Object -ComObject WScript.Shell).CreateShortcut(${q(f)}); $s.TargetPath=${q(process.execPath)}; $s.Arguments=${q(`"${script}" shell`)}; $s.Save()`);
      continue;
    }
    const sh = (s) => `'${s.replaceAll("'", "'\\''")}'`;
    const dq = (s) => `"${s.replace(/[\\"`$]/g, "\\$&").replaceAll("%", "%%")}"`;
    const text = process.platform === "darwin"
      ? `#!/bin/sh\nexec ${sh(process.execPath)} ${sh(script)} shell\n`
      : ["[Desktop Entry]", "Type=Application", "Name=CosmicStudio shell (npm)", "Comment=Stellar evolution in the terminal",
         "Comment[tr]=Terminalde yıldız evrimi", `Exec=${dq(process.execPath)} ${dq(script)} shell`, "Icon=applications-science",
         "Terminal=true", "Categories=Education;Science;Astronomy;", ""].join("\n");
    mkdirSync(dirname(f), { recursive: true });
    writeFileSync(f, text);
    chmodSync(f, 0o755);
  }
  return files;
}

export function remove() {
  return targets().filter((f) => existsSync(f) && (rmSync(f), true));
}
