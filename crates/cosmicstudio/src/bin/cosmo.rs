//! `cosmo` — command-line front end of CosmicStudio.

#[path = "../shortcut.rs"]
mod shortcut;

use std::collections::HashMap;
use std::io::Write;
use std::process::ExitCode;

use cosmicstudio::{evolve, interior, lane_emden, presets, spectral_type, zams, Options, Phase, Track, VERSION};

const HELP: &str = "\
cosmo — stellar evolution from the terminal (CosmicStudio)

USAGE
  cosmo <command> [arguments] [options]

COMMANDS
  evolve <mass|star>       Full life of one star (table, csv or json)
  phases <mass|star>       How long the star spends in each phase
  fate <mass>...           Final remnant for several masses
  zams <mass>...           Zero-age main-sequence properties
  interior <mass> [R]      Polytropic interior profile (ρ, T, P, ε)
  polytrope <n>            Lane–Emden solution ξ₁, ρc/ρ̄ …
  shell                    Type commands one after another, without `cosmo` in front
  shortcut [remove]        Put CosmicStudio in the application menu and on the desktop
  presets                  Well-known stars you can use by name
  version                  Print the version

OPTIONS
  -z, --z <Z>              Metallicity (default 0.02, the solar value of the fits)
      --until <Myr>        Stop at this age instead of following the star to its remnant
      --eta <η>            Reimers wind efficiency (default 0.5, 0 = no winds)
  -n, --points <N>         Thin the output to about N rows (evolve)
  -f, --format <fmt>       table | csv | json (default table)
  -o, --out <file>         Write to a file instead of the terminal
      --poly <n>           Polytropic index for `interior` (default 3)

EXAMPLES
  cosmo evolve sun
  cosmo evolve 20 --z 0.004 -f csv -o star20.csv
  cosmo fate 0.8 1 3 8 12 25 40
  cosmo interior 1 --poly 3
";

struct Args {
    pos: Vec<String>,
    opt: HashMap<String, String>,
}

fn parse(argv: &[String]) -> Result<Args, String> {
    let mut pos = Vec::new();
    let mut opt = HashMap::new();
    let mut i = 0;
    let alias = |s: &str| -> String {
        match s {
            "-z" => "z",
            "-n" => "points",
            "-f" => "format",
            "-o" => "out",
            "-h" => "help",
            other => other.trim_start_matches("--"),
        }
        .to_string()
    };
    while i < argv.len() {
        let a = &argv[i];
        if a == "-h" || a == "--help" {
            opt.insert("help".into(), "1".into());
        } else if a.starts_with('-') && a.len() > 1 && a.parse::<f64>().is_err() {
            let (k, v) = if let Some((k, v)) = a.split_once('=') {
                (alias(k), v.to_string())
            } else {
                i += 1;
                let v = argv.get(i).ok_or_else(|| format!("missing value for {a}"))?.clone();
                (alias(a), v)
            };
            opt.insert(k, v);
        } else {
            pos.push(a.clone());
        }
        i += 1;
    }
    Ok(Args { pos, opt })
}

impl Args {
    fn f(&self, k: &str, d: f64) -> Result<f64, String> {
        match self.opt.get(k) {
            Some(v) => v.parse().map_err(|_| format!("--{k} expects a number, got '{v}'")),
            None => Ok(d),
        }
    }
    fn s(&self, k: &str, d: &str) -> String {
        self.opt.get(k).cloned().unwrap_or_else(|| d.to_string())
    }
}

/// A mass in M☉ or the name of a preset star; returns (mass, z override).
fn mass_of(s: &str) -> Result<(f64, Option<f64>), String> {
    if let Ok(m) = s.parse::<f64>() {
        if !(0.08..=150.0).contains(&m) {
            return Err(format!("mass {m} is outside 0.08–150 M☉"));
        }
        return Ok((m, None));
    }
    presets::find(s).map(|p| (p.mass, Some(p.z))).ok_or_else(|| format!("unknown star '{s}' (see `cosmo presets`)"))
}

fn fmt_t(myr: f64) -> String {
    if myr >= 1000.0 {
        format!("{:.3} Gyr", myr / 1000.0)
    } else if myr >= 1.0 {
        format!("{:.3} Myr", myr)
    } else {
        format!("{:.0} yr", myr * 1e6)
    }
}

fn g(x: f64) -> String {
    if x == 0.0 {
        "0".into()
    } else if x.abs() >= 1e4 || x.abs() < 1e-3 {
        format!("{:.3e}", x)
    } else {
        format!("{:.4}", x)
    }
}

fn table(head: &[&str], rows: &[Vec<String>]) -> String {
    let mut w: Vec<usize> = head.iter().map(|h| h.chars().count()).collect();
    for r in rows {
        for (i, c) in r.iter().enumerate() {
            w[i] = w[i].max(c.chars().count());
        }
    }
    let mut out = String::new();
    let line = |cells: Vec<String>| -> String {
        cells.iter().enumerate().map(|(i, c)| format!("{:>width$}", c, width = w[i])).collect::<Vec<_>>().join("  ")
    };
    out += &line(head.iter().map(|s| s.to_string()).collect());
    out.push('\n');
    out += &w.iter().map(|&n| "─".repeat(n)).collect::<Vec<_>>().join("  ");
    out.push('\n');
    for r in rows {
        out += &line(r.clone());
        out.push('\n');
    }
    out
}

fn csv(head: &[&str], rows: &[Vec<String>]) -> String {
    let mut out = head.join(",");
    out.push('\n');
    for r in rows {
        out += &r.join(",");
        out.push('\n');
    }
    out
}

fn emit(a: &Args, text: String) -> Result<(), String> {
    match a.opt.get("out") {
        Some(p) => {
            std::fs::write(p, text).map_err(|e| format!("cannot write {p}: {e}"))?;
            eprintln!("wrote {p}");
            Ok(())
        }
        None => {
            let _ = std::io::stdout().write_all(text.as_bytes());
            Ok(())
        }
    }
}

fn options(a: &Args, zdef: Option<f64>) -> Result<Options, String> {
    let mut o = Options::default();
    o.z = a.f("z", zdef.unwrap_or(0.02))?;
    if a.opt.contains_key("z") && !(1e-4..=0.03).contains(&o.z) {
        return Err("--z must be between 0.0001 and 0.03".into());
    }
    o.neta = a.f("eta", 0.5)?;
    if a.opt.contains_key("until") {
        o.t_end = Some(a.f("until", 0.0)?);
    }
    Ok(o)
}

fn track_rows(t: &Track) -> Vec<Vec<String>> {
    t.samples
        .iter()
        .map(|s| {
            vec![
                g(s.t),
                s.phase().code().to_string(),
                g(s.mass),
                g(s.core_mass),
                g(s.radius),
                g(s.luminosity),
                format!("{:.0}", s.teff),
                spectral_type(s.teff),
                g(s.mdot),
            ]
        })
        .collect()
}

fn cmd_evolve(a: &Args) -> Result<(), String> {
    let spec = a.pos.get(1).ok_or("usage: cosmo evolve <mass|star>")?;
    let (m, zd) = mass_of(spec)?;
    let o = options(a, zd)?;
    let mut t = evolve(m, &o);
    let n = a.f("points", 0.0)? as usize;
    if n > 0 {
        t = t.resample(n);
    } else if a.s("format", "table") == "table" {
        t = t.resample(60);
    }
    let head = ["age_myr", "type", "mass", "core_mass", "radius", "luminosity", "teff_k", "spectral", "mdot_msun_yr"];
    match a.s("format", "table").as_str() {
        "json" => emit(a, serde_json::to_string_pretty(&t).map_err(|e| e.to_string())?),
        "csv" => emit(a, csv(&head, &track_rows(&t))),
        _ => {
            let mut s = format!(
                "{:.3} M☉ star, Z = {}  →  {} after {}\n\n",
                m,
                o.z,
                t.fate().name(),
                fmt_t(t.events.iter().filter(|e| e.to >= 10).map(|e| e.t).next().unwrap_or(t.final_sample().t))
            );
            s += &table(&head, &track_rows(&t));
            if !t.events.is_empty() {
                s += "\nmilestones\n";
                for e in &t.events {
                    s += &format!("  {:>12}  {}\n", fmt_t(e.t), e.label);
                }
            }
            emit(a, s)
        }
    }
}

fn cmd_phases(a: &Args) -> Result<(), String> {
    let spec = a.pos.get(1).ok_or("usage: cosmo phases <mass|star>")?;
    let (m, zd) = mass_of(spec)?;
    let o = options(a, zd)?;
    let t = evolve(m, &o);
    let total: f64 = t.phases().iter().filter(|p| p.kw <= 9).map(|p| p.duration).sum();
    let rows: Vec<Vec<String>> = t
        .phases()
        .iter()
        .map(|p| {
            let share = if p.kw <= 9 && total > 0.0 { format!("{:.2} %", 100.0 * p.duration / total) } else { "".into() };
            vec![p.code.clone(), p.name.clone(), fmt_t(p.start), fmt_t(p.duration), share]
        })
        .collect();
    let head = ["code", "phase", "starts", "lasts", "of life"];
    match a.s("format", "table").as_str() {
        "json" => emit(a, serde_json::to_string_pretty(&t.phases()).map_err(|e| e.to_string())?),
        "csv" => emit(a, csv(&head, &rows)),
        _ => emit(a, format!("{:.3} M☉, Z = {}\n\n{}", m, o.z, table(&head, &rows))),
    }
}

fn cmd_fate(a: &Args) -> Result<(), String> {
    if a.pos.len() < 2 {
        return Err("usage: cosmo fate <mass>...".into());
    }
    let mut rows = Vec::new();
    let mut js = Vec::new();
    for spec in &a.pos[1..] {
        let (m, zd) = mass_of(spec)?;
        let o = options(a, zd)?;
        let t = evolve(m, &o);
        let f = t.final_sample();
        let death = t.events.iter().find(|e| e.to >= 10).map(|e| e.t);
        let ms = t.main_sequence_lifetime();
        rows.push(vec![
            g(m),
            ms.map(fmt_t).unwrap_or_else(|| "> run".into()),
            death.map(fmt_t).unwrap_or_else(|| "still burning".into()),
            f.phase().name().to_string(),
            if f.kw >= 10 && f.kw < 15 { format!("{:.3}", f.mass) } else { "—".into() },
        ]);
        js.push(serde_json::json!({
            "mass": m, "z": o.z, "ms_lifetime_myr": ms, "death_myr": death,
            "fate": f.phase(), "fate_name": f.phase().name(), "remnant_mass": if f.kw >= 10 { Some(f.mass) } else { None }
        }));
    }
    let head = ["M₀ [M☉]", "main sequence", "nuclear life", "fate", "remnant [M☉]"];
    match a.s("format", "table").as_str() {
        "json" => emit(a, serde_json::to_string_pretty(&js).map_err(|e| e.to_string())?),
        "csv" => emit(a, csv(&["mass", "ms", "life", "fate", "remnant"], &rows)),
        _ => emit(a, table(&head, &rows)),
    }
}

fn cmd_zams(a: &Args) -> Result<(), String> {
    if a.pos.len() < 2 {
        return Err("usage: cosmo zams <mass>...".into());
    }
    let mut rows = Vec::new();
    let mut js = Vec::new();
    for spec in &a.pos[1..] {
        let (m, zd) = mass_of(spec)?;
        let z = a.f("z", zd.unwrap_or(0.02))?;
        let r = zams(m, z);
        rows.push(vec![g(r.mass), g(r.luminosity), g(r.radius), format!("{:.0}", r.teff), r.spectral_type.clone(), fmt_t(r.t_ms)]);
        js.push(r);
    }
    let head = ["M [M☉]", "L [L☉]", "R [R☉]", "Teff [K]", "type", "t_MS"];
    match a.s("format", "table").as_str() {
        "json" => emit(a, serde_json::to_string_pretty(&js).map_err(|e| e.to_string())?),
        "csv" => emit(a, csv(&["mass", "luminosity", "radius", "teff", "spectral", "t_ms_myr"], &rows)),
        _ => emit(a, table(&head, &rows)),
    }
}

fn cmd_interior(a: &Args) -> Result<(), String> {
    let spec = a.pos.get(1).ok_or("usage: cosmo interior <mass> [radius]")?;
    let (m, zd) = mass_of(spec)?;
    let z = a.f("z", zd.unwrap_or(0.02))?;
    let r = match a.pos.get(2) {
        Some(v) => v.parse::<f64>().map_err(|_| "radius must be a number (R☉)")?,
        None => zams(m, z).radius,
    };
    let n = a.f("poly", 3.0)?;
    let p = interior(m, r, 0.76 - 3.0 * z, z, n, a.f("points", 21.0)? as usize);
    let rows: Vec<Vec<String>> = (0..p.r.len())
        .map(|i| vec![format!("{:.3}", p.r[i]), format!("{:.4}", p.m[i]), g(p.rho[i]), g(p.temperature[i]), g(p.pressure[i]), g(p.epsilon[i])])
        .collect();
    let head = ["r/R", "m/M", "ρ [g/cm³]", "T [K]", "P [dyn/cm²]", "ε [erg/g/s]"];
    match a.s("format", "table").as_str() {
        "json" => emit(a, serde_json::to_string_pretty(&p).map_err(|e| e.to_string())?),
        "csv" => emit(a, csv(&["r", "m", "rho", "T", "P", "eps"], &rows)),
        _ => emit(
            a,
            format!(
                "n = {n} polytrope, M = {m} M☉, R = {:.3} R☉\nρc = {}  Tc = {}  Pc = {}  β = {:.4}  L_nuc ≈ {} L☉\n\n{}",
                r,
                g(p.central_density),
                g(p.central_temperature),
                g(p.central_pressure),
                p.beta,
                g(p.nuclear_luminosity),
                table(&head, &rows)
            ),
        ),
    }
}

fn cmd_polytrope(a: &Args) -> Result<(), String> {
    let n: f64 = a.pos.get(1).ok_or("usage: cosmo polytrope <n>")?.parse().map_err(|_| "n must be a number")?;
    let p = lane_emden(n, 1e-4);
    emit(
        a,
        format!(
            "Lane–Emden n = {}\n  ξ₁          = {:.5}\n  −ξ₁²θ'(ξ₁) = {:.5}\n  ρc / ρ̄     = {:.4}\n",
            p.n, p.xi1, p.mass_constant, p.density_contrast
        ),
    )
}

fn cmd_presets(a: &Args) -> Result<(), String> {
    let rows: Vec<Vec<String>> = presets::PRESETS.iter().map(|p| vec![p.key.to_string(), p.name.to_string(), g(p.mass), g(p.z)]).collect();
    match a.s("format", "table").as_str() {
        "json" => emit(a, serde_json::to_string_pretty(&presets::PRESETS).map_err(|e| e.to_string())?),
        _ => emit(a, table(&["key", "star", "M₀ [M☉]", "Z"], &rows)),
    }
}

fn main() -> ExitCode {
    let argv: Vec<String> = std::env::args().skip(1).collect();
    run(&argv)
}

fn cmd_shell() -> Result<(), String> {
    println!("CosmicStudio {VERSION}. Try: evolve sun, fate 1 20 40, presets, help, exit");
    let stdin = std::io::stdin();
    loop {
        print!("cosmo> ");
        let _ = std::io::stdout().flush();
        let mut line = String::new();
        if stdin.read_line(&mut line).map_err(|e| e.to_string())? == 0 {
            println!();
            return Ok(());
        }
        let words: Vec<String> = line.split_whitespace().map(String::from).collect();
        match words.first().map(String::as_str) {
            None | Some("shell") => {}
            Some("exit" | "quit") => return Ok(()),
            _ => {
                let _ = run(&words);
            }
        }
    }
}

fn cmd_shortcut(a: &Args) -> Result<(), String> {
    let gone = a.pos.get(1).map(String::as_str) == Some("remove");
    let files = if gone { shortcut::remove()? } else { shortcut::create()? };
    for f in &files {
        println!("{} {}", if gone { "removed" } else { "created" }, f.display());
    }
    if files.is_empty() {
        println!("there was no shortcut to remove");
    }
    Ok(())
}

fn run(argv: &[String]) -> ExitCode {
    let a = match parse(argv) {
        Ok(a) => a,
        Err(e) => {
            eprintln!("cosmo: {e}");
            return ExitCode::from(2);
        }
    };
    let cmd = a.pos.first().map(|s| s.as_str()).unwrap_or("");
    if a.opt.contains_key("help") || cmd.is_empty() || cmd == "help" {
        print!("{HELP}");
        return ExitCode::SUCCESS;
    }
    let r = match cmd {
        "evolve" | "track" => cmd_evolve(&a),
        "phases" => cmd_phases(&a),
        "fate" => cmd_fate(&a),
        "zams" => cmd_zams(&a),
        "interior" => cmd_interior(&a),
        "polytrope" => cmd_polytrope(&a),
        "presets" | "stars" => cmd_presets(&a),
        "shell" => cmd_shell(),
        "shortcut" => cmd_shortcut(&a),
        "version" | "--version" => {
            println!("cosmo {VERSION}");
            Ok(())
        }
        "types" => {
            for p in Phase::ALL {
                println!("{:>2}  {:<6} {}", p.kw(), p.code(), p.name());
            }
            Ok(())
        }
        other => Err(format!("unknown command '{other}' — try `cosmo --help`")),
    };
    match r {
        Ok(()) => ExitCode::SUCCESS,
        Err(e) => {
            eprintln!("cosmo: {e}");
            ExitCode::from(1)
        }
    }
}
