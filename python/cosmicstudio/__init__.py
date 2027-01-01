"""CosmicStudio — the life of a star, from the zero-age main sequence to its remnant.

The physics runs in a compiled Rust engine (the Single Stellar Evolution formulae
of Hurley, Pols & Tout 2000). This module wraps it in plain Python objects::

    >>> import cosmicstudio as cs
    >>> sun = cs.evolve(1.0)
    >>> sun.fate.name
    'Carbon–oxygen white dwarf'
    >>> round(sun.main_sequence_lifetime / 1000, 1)   # Gyr
    11.0
"""
from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass, field
from typing import Dict, Iterator, List, Optional

from . import _core

__version__ = "0.0.2"
CORE_VERSION: str = _core.CORE_VERSION

__all__ = [
    "evolve", "zams", "interior", "polytrope", "presets", "preset", "phase_info", "spectral_type",
    "Track", "Sample", "Event", "PhaseSpan", "PhaseInfo", "Zams", "Profile", "Preset",
]


@dataclass(frozen=True)
class PhaseInfo:
    kw: int
    code: str
    name: str
    name_tr: str
    color: str
    description: str

    @property
    def is_remnant(self) -> bool:
        return self.kw >= 10


_PHASES: List[PhaseInfo] = [PhaseInfo(**p) for p in json.loads(_core.phases_json())]


def phase_info(kw: int) -> PhaseInfo:
    """Metadata of stellar type ``kw`` (0 … 15, Hurley et al. 2000)."""
    return _PHASES[max(0, min(15, int(kw)))]


@dataclass(frozen=True)
class Sample:
    t: float
    """Age since the ZAMS in Myr."""
    kw: int
    mass: float
    core_mass: float
    radius: float
    luminosity: float
    teff: float
    core_radius: float
    envelope_mass: float
    envelope_depth: float
    mdot: float

    @property
    def phase(self) -> PhaseInfo:
        return phase_info(self.kw)

    @property
    def spectral_type(self) -> str:
        return spectral_type(self.teff)


@dataclass(frozen=True)
class Event:
    t: float
    index: int
    from_kw: int
    to_kw: int
    label: str


@dataclass(frozen=True)
class PhaseSpan:
    kw: int
    code: str
    name: str
    start: float
    end: float
    duration: float
    start_index: int
    end_index: int


@dataclass
class Track:
    initial_mass: float
    z: float
    samples: List[Sample]
    events: List[Event]
    phases: List[PhaseSpan]
    _columns: Optional[Dict[str, list]] = field(default=None, repr=False)

    def __len__(self) -> int:
        return len(self.samples)

    def __iter__(self) -> Iterator[Sample]:
        return iter(self.samples)

    def __getitem__(self, i: int) -> Sample:
        return self.samples[i]

    @property
    def final(self) -> Sample:
        return self.samples[-1]

    @property
    def fate(self) -> PhaseInfo:
        return self.final.phase

    @property
    def main_sequence_lifetime(self) -> Optional[float]:
        """Time (Myr) at which core hydrogen runs out, if reached."""
        for e in self.events:
            if e.from_kw <= 1:
                return e.t
        return None

    @property
    def death_time(self) -> Optional[float]:
        """Time (Myr) at which nuclear burning ends and the remnant forms."""
        for e in self.events:
            if e.to_kw >= 10:
                return e.t
        return None

    def columns(self) -> Dict[str, list]:
        """Column-oriented view, ready for ``numpy.asarray`` or ``pandas.DataFrame``."""
        if self._columns is None:
            names = Sample.__dataclass_fields__.keys()
            self._columns = {n: [getattr(s, n) for s in self.samples] for n in names}
        return self._columns

    def at(self, t: float) -> Sample:
        """Sample interpolated at age ``t`` (Myr); holds the value across phase jumps."""
        s = self.samples
        if t <= s[0].t:
            return s[0]
        if t >= s[-1].t:
            return s[-1]
        lo, hi = 0, len(s) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if s[mid].t <= t:
                lo = mid
            else:
                hi = mid
        a, b = s[lo], s[hi]
        if a.kw != b.kw or b.t == a.t:
            return a
        f = (t - a.t) / (b.t - a.t)
        vals = {}
        for n in Sample.__dataclass_fields__:
            x, y = getattr(a, n), getattr(b, n)
            vals[n] = a.kw if n == "kw" else x + f * (y - x)
        vals["t"] = t
        return Sample(**vals)

    def to_csv(self, path: Optional[str] = None) -> str:
        buf = io.StringIO()
        w = csv.writer(buf)
        names = list(Sample.__dataclass_fields__.keys())
        w.writerow(names + ["phase", "spectral_type"])
        for s in self.samples:
            w.writerow([getattr(s, n) for n in names] + [s.phase.code, s.spectral_type])
        text = buf.getvalue()
        if path:
            with open(path, "w", encoding="utf-8", newline="") as fh:
                fh.write(text)
        return text

    def to_dict(self) -> dict:
        return {
            "initial_mass": self.initial_mass,
            "z": self.z,
            "samples": [s.__dict__ for s in self.samples],
            "events": [e.__dict__ for e in self.events],
            "phases": [p.__dict__ for p in self.phases],
        }

    def to_json(self, path: Optional[str] = None, indent: int = 2) -> str:
        text = json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
        return text


def evolve(mass: float, z: float = 0.02, t_end: Optional[float] = None, *, remnant_time: float = 2000.0,
           eta: float = 0.5, points: int = 0) -> Track:
    """Evolve a star of initial ``mass`` (M☉, 0.08–150) at metallicity ``z``.

    ``t_end`` stops at a given age in Myr; by default the star is followed to its remnant
    and then for ``remnant_time`` Myr of cooling. ``eta`` is the Reimers wind efficiency.
    ``points`` thins the result to about that many samples (phase boundaries are kept).
    """
    d = json.loads(_core.evolve_json(float(mass), float(z), None if t_end is None else float(t_end),
                                     float(remnant_time), float(eta), int(points)))
    tr = d["track"]
    samples = [Sample(**s) for s in tr["samples"]]
    events = [Event(t=e["t"], index=e["index"], from_kw=e["from"], to_kw=e["to"], label=e["label"]) for e in tr["events"]]
    phases = [PhaseSpan(**p) for p in d["phases"]]
    return Track(tr["initial_mass"], tr["z"], samples, events, phases)


@dataclass(frozen=True)
class Zams:
    mass: float
    z: float
    luminosity: float
    radius: float
    teff: float
    spectral_type: str
    t_ms: float
    t_bgb: float


def zams(mass: float, z: float = 0.02) -> Zams:
    """Zero-age main-sequence properties (Tout et al. 1996 fits)."""
    return Zams(**json.loads(_core.zams_json(float(mass), float(z))))


@dataclass(frozen=True)
class Profile:
    n: float
    mass: float
    radius: float
    r: List[float]
    m: List[float]
    rho: List[float]
    temperature: List[float]
    pressure: List[float]
    epsilon: List[float]
    eps_pp: List[float]
    eps_cno: List[float]
    eps_3alpha: List[float]
    central_density: float
    central_temperature: float
    central_pressure: float
    beta: float
    nuclear_luminosity: float


def interior(mass: float, radius: Optional[float] = None, *, x: float = 0.7, z: float = 0.02, n: float = 3.0,
             points: int = 200) -> Profile:
    """Polytropic interior (n = 3 is Eddington's standard model) scaled to ``mass`` and ``radius``."""
    if radius is None:
        radius = zams(mass, z).radius
    return Profile(**json.loads(_core.interior_json(float(mass), float(radius), float(x), float(z), float(n), int(points))))


def polytrope(n: float) -> dict:
    """Lane–Emden solution of index ``n``: ξ, θ, θ', ξ₁, −ξ₁²θ'(ξ₁), ρc/ρ̄."""
    return json.loads(_core.polytrope_json(float(n), 1e-3))


@dataclass(frozen=True)
class Preset:
    key: str
    name: str
    mass: float
    z: float
    note: str


def presets() -> List[Preset]:
    """Well-known stars with approximate initial masses."""
    return [Preset(**p) for p in json.loads(_core.presets_json())]


def preset(key: str) -> Preset:
    k = key.lower().replace(" ", "").replace("-", "").replace("_", "")
    for p in presets():
        if p.key == k or p.name.lower().replace(" ", "").replace("-", "") == k:
            return p
    raise KeyError(f"unknown star {key!r}; try one of {[p.key for p in presets()]}")


def spectral_type(teff: float) -> str:
    """MK spectral type (e.g. 'G2') for an effective temperature in K."""
    return _core.spectral_type(float(teff))
