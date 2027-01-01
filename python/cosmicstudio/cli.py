"""`cosmo` — CosmicStudio from the terminal (Python front end, same commands as the Rust binary)."""
from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional, Sequence, Tuple

import cosmicstudio as cs


def _fmt_t(myr: Optional[float]) -> str:
    if myr is None:
        return "—"
    if myr >= 1000:
        return f"{myr / 1000:.3f} Gyr"
    if myr >= 1:
        return f"{myr:.3f} Myr"
    return f"{myr * 1e6:.0f} yr"


def _g(x: float) -> str:
    if x == 0:
        return "0"
    if abs(x) >= 1e4 or abs(x) < 1e-3:
        return f"{x:.3e}"
    return f"{x:.4f}"


def _table(head: Sequence[str], rows: List[List[str]]) -> str:
    w = [len(h) for h in head]
    for r in rows:
        for i, c in enumerate(r):
            w[i] = max(w[i], len(c))
    line = lambda cells: "  ".join(c.rjust(w[i]) for i, c in enumerate(cells))  # noqa: E731
    out = [line(head), "  ".join("─" * n for n in w)] + [line(r) for r in rows]
    return "\n".join(out) + "\n"


def _csv(head: Sequence[str], rows: List[List[str]]) -> str:
    return "\n".join([",".join(head)] + [",".join(r) for r in rows]) + "\n"


def _emit(args, text: str) -> None:
    if getattr(args, "out", None):
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"wrote {args.out}", file=sys.stderr)
    else:
        sys.stdout.write(text)


def _mass(spec: str) -> Tuple[float, Optional[float]]:
    try:
        m = float(spec)
    except ValueError:
        try:
            p = cs.preset(spec)
        except KeyError as e:
            raise SystemExit(f"cosmo: {e.args[0]}")
        return p.mass, p.z
    if not 0.08 <= m <= 150:
        raise SystemExit(f"cosmo: mass {m} is outside 0.08–150 M☉")
    return m, None


def _z(args, zdef: Optional[float]) -> float:
    z = args.z if args.z is not None else (zdef if zdef is not None else 0.02)
    if not 1e-4 <= z <= 0.03:
        raise SystemExit("cosmo: --z must be between 0.0001 and 0.03")
    return z


def cmd_evolve(args) -> None:
    m, zd = _mass(args.star)
    z = _z(args, zd)
    pts = args.points or (60 if args.format == "table" else 0)
    t = cs.evolve(m, z, args.until, eta=args.eta, points=pts)
    head = ["age_myr", "type", "mass", "core_mass", "radius", "luminosity", "teff_k", "spectral", "mdot_msun_yr"]
    rows = [[_g(s.t), s.phase.code, _g(s.mass), _g(s.core_mass), _g(s.radius), _g(s.luminosity), f"{s.teff:.0f}",
             s.spectral_type, _g(s.mdot)] for s in t]
    if args.format == "json":
        _emit(args, t.to_json())
    elif args.format == "csv":
        _emit(args, _csv(head, rows))
    else:
        text = f"{m:.3f} M☉ star, Z = {z}  →  {t.fate.name} after {_fmt_t(t.death_time or t.final.t)}\n\n"
        text += _table(head, rows)
        if t.events:
            text += "\nmilestones\n" + "".join(f"  {_fmt_t(e.t):>12}  {e.label}\n" for e in t.events)
        _emit(args, text)


def cmd_phases(args) -> None:
    m, zd = _mass(args.star)
    z = _z(args, zd)
    t = cs.evolve(m, z, args.until, eta=args.eta)
    total = sum(p.duration for p in t.phases if p.kw <= 9)
    rows = [[p.code, p.name, _fmt_t(p.start), _fmt_t(p.duration),
             f"{100 * p.duration / total:.2f} %" if p.kw <= 9 and total > 0 else ""] for p in t.phases]
    head = ["code", "phase", "starts", "lasts", "of life"]
    if args.format == "json":
        _emit(args, json.dumps([p.__dict__ for p in t.phases], indent=2, ensure_ascii=False))
    elif args.format == "csv":
        _emit(args, _csv(head, rows))
    else:
        _emit(args, f"{m:.3f} M☉, Z = {z}\n\n" + _table(head, rows))


def cmd_fate(args) -> None:
    rows, js = [], []
    for spec in args.stars:
        m, zd = _mass(spec)
        z = _z(args, zd)
        t = cs.evolve(m, z, args.until, eta=args.eta)
        f = t.final
        rem = f.mass if 10 <= f.kw < 15 else None
        rows.append([_g(m), _fmt_t(t.main_sequence_lifetime), _fmt_t(t.death_time) if t.death_time else "still burning",
                     f.phase.name, f"{rem:.3f}" if rem is not None else "—"])
        js.append({"mass": m, "z": z, "ms_lifetime_myr": t.main_sequence_lifetime, "death_myr": t.death_time,
                   "fate": f.phase.code, "fate_name": f.phase.name, "remnant_mass": rem})
    if args.format == "json":
        _emit(args, json.dumps(js, indent=2, ensure_ascii=False))
    elif args.format == "csv":
        _emit(args, _csv(["mass", "ms", "life", "fate", "remnant"], rows))
    else:
        _emit(args, _table(["M₀ [M☉]", "main sequence", "nuclear life", "fate", "remnant [M☉]"], rows))


def cmd_zams(args) -> None:
    rows, js = [], []
    for spec in args.stars:
        m, zd = _mass(spec)
        r = cs.zams(m, _z(args, zd))
        rows.append([_g(r.mass), _g(r.luminosity), _g(r.radius), f"{r.teff:.0f}", r.spectral_type, _fmt_t(r.t_ms)])
        js.append(r.__dict__)
    if args.format == "json":
        _emit(args, json.dumps(js, indent=2, ensure_ascii=False))
    elif args.format == "csv":
        _emit(args, _csv(["mass", "luminosity", "radius", "teff", "spectral", "t_ms_myr"], rows))
    else:
        _emit(args, _table(["M [M☉]", "L [L☉]", "R [R☉]", "Teff [K]", "type", "t_MS"], rows))


def cmd_interior(args) -> None:
    m, zd = _mass(args.star)
    z = _z(args, zd)
    p = cs.interior(m, args.radius, x=0.76 - 3 * z, z=z, n=args.poly, points=args.points or 21)
    rows = [[f"{p.r[i]:.3f}", f"{p.m[i]:.4f}", _g(p.rho[i]), _g(p.temperature[i]), _g(p.pressure[i]), _g(p.epsilon[i])]
            for i in range(len(p.r))]
    if args.format == "json":
        _emit(args, json.dumps(p.__dict__, indent=2))
    elif args.format == "csv":
        _emit(args, _csv(["r", "m", "rho", "T", "P", "eps"], rows))
    else:
        head = f"n = {p.n:g} polytrope, M = {m:g} M☉, R = {p.radius:.3f} R☉\n"
        head += (f"ρc = {_g(p.central_density)}  Tc = {_g(p.central_temperature)}  Pc = {_g(p.central_pressure)}  "
                 f"β = {p.beta:.4f}  L_nuc ≈ {_g(p.nuclear_luminosity)} L☉\n\n")
        _emit(args, head + _table(["r/R", "m/M", "ρ [g/cm³]", "T [K]", "P [dyn/cm²]", "ε [erg/g/s]"], rows))


def cmd_polytrope(args) -> None:
    p = cs.polytrope(args.n)
    _emit(args, f"Lane–Emden n = {p['n']:g}\n  ξ₁          = {p['xi1']:.5f}\n"
                f"  −ξ₁²θ'(ξ₁) = {p['mass_constant']:.5f}\n  ρc / ρ̄     = {p['density_contrast']:.4f}\n")


def cmd_presets(args) -> None:
    ps = cs.presets()
    if args.format == "json":
        _emit(args, json.dumps([p.__dict__ for p in ps], indent=2, ensure_ascii=False))
    else:
        _emit(args, _table(["key", "star", "M₀ [M☉]", "Z"], [[p.key, p.name, _g(p.mass), _g(p.z)] for p in ps]))


def cmd_types(args) -> None:
    for kw in range(16):
        p = cs.phase_info(kw)
        print(f"{kw:>2}  {p.code:<6} {p.name}")


def cmd_gui(args) -> None:
    from cosmicstudio.gui.app import main as gui_main

    gui_main([] if args.star is None else [args.star])


def cmd_shortcut(args) -> None:
    from cosmicstudio import shortcut

    gone = args.action == "remove"
    files = shortcut.remove() if gone else shortcut.create()
    for f in files:
        print("removed" if gone else "created", f)
    if not files:
        print("there was no shortcut to remove")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="cosmo", description="CosmicStudio — stellar evolution from the terminal.",
                                epilog="examples:  cosmo evolve sun   ·   cosmo fate 0.8 1 3 8 12 25 40   ·   cosmo gui betelgeuse",
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version=f"cosmo {cs.__version__} (engine {cs.CORE_VERSION})")
    sub = p.add_subparsers(dest="cmd", metavar="<command>")

    def common(sp, points=True):
        sp.add_argument("-z", "--z", type=float, default=None, help="metallicity Z (default 0.02)")
        sp.add_argument("--until", type=float, default=None, metavar="MYR", help="stop at this age (Myr)")
        sp.add_argument("--eta", type=float, default=0.5, help="Reimers wind efficiency (default 0.5)")
        sp.add_argument("-f", "--format", choices=["table", "csv", "json"], default="table")
        sp.add_argument("-o", "--out", default=None, help="write to a file")
        if points:
            sp.add_argument("-n", "--points", type=int, default=0, help="thin the output to about N rows")

    sp = sub.add_parser("evolve", help="full life of one star", aliases=["track"])
    sp.add_argument("star", help="mass in M☉ or a star name (see `cosmo presets`)")
    common(sp)
    sp.set_defaults(fn=cmd_evolve)

    sp = sub.add_parser("phases", help="time spent in each phase")
    sp.add_argument("star")
    common(sp, points=False)
    sp.set_defaults(fn=cmd_phases)

    sp = sub.add_parser("fate", help="final remnant for several masses")
    sp.add_argument("stars", nargs="+")
    common(sp, points=False)
    sp.set_defaults(fn=cmd_fate)

    sp = sub.add_parser("zams", help="zero-age main-sequence properties")
    sp.add_argument("stars", nargs="+")
    sp.add_argument("-z", "--z", type=float, default=None)
    sp.add_argument("-f", "--format", choices=["table", "csv", "json"], default="table")
    sp.add_argument("-o", "--out", default=None)
    sp.set_defaults(fn=cmd_zams)

    sp = sub.add_parser("interior", help="polytropic interior profile")
    sp.add_argument("star")
    sp.add_argument("radius", nargs="?", type=float, default=None, help="radius in R☉ (default: ZAMS)")
    sp.add_argument("--poly", type=float, default=3.0, help="polytropic index (default 3)")
    sp.add_argument("-z", "--z", type=float, default=None)
    sp.add_argument("-n", "--points", type=int, default=0)
    sp.add_argument("-f", "--format", choices=["table", "csv", "json"], default="table")
    sp.add_argument("-o", "--out", default=None)
    sp.set_defaults(fn=cmd_interior)

    sp = sub.add_parser("polytrope", help="Lane–Emden solution")
    sp.add_argument("n", type=float)
    sp.set_defaults(fn=cmd_polytrope, out=None)

    sp = sub.add_parser("presets", help="well-known stars", aliases=["stars"])
    sp.add_argument("-f", "--format", choices=["table", "json"], default="table")
    sp.set_defaults(fn=cmd_presets, out=None)

    sp = sub.add_parser("types", help="the 16 stellar types")
    sp.set_defaults(fn=cmd_types)

    sp = sub.add_parser("gui", help="open the desktop app")
    sp.add_argument("star", nargs="?", default=None)
    sp.set_defaults(fn=cmd_gui)

    sp = sub.add_parser("shortcut", help="put the desktop app in the application menu and on the desktop")
    sp.add_argument("action", nargs="?", choices=["create", "remove"], default="create")
    sp.set_defaults(fn=cmd_shortcut)

    sp = sub.add_parser("version", help="print the version")
    sp.set_defaults(fn=lambda a: print(f"cosmo {cs.__version__} (engine {cs.CORE_VERSION})"))
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "cmd", None):
        parser.print_help()
        return 0
    args.fn(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
