"""Small helpers shared by the widgets."""
from __future__ import annotations

import math
from typing import Tuple


def blackbody(teff: float) -> Tuple[int, int, int]:
    """Approximate sRGB colour of a blackbody (Tanner Helland fit, 1000–40000 K)."""
    t = max(1000.0, min(40000.0, teff)) / 100.0
    r = 255.0 if t <= 66 else 329.698727446 * (t - 60) ** -0.1332047592
    g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * (t - 60) ** -0.0755148492
    if t >= 66:
        b = 255.0
    elif t <= 19:
        b = 0.0
    else:
        b = 138.5177312231 * math.log(t - 10) - 305.0447927307
    clamp = lambda v: int(max(0, min(255, v)))  # noqa: E731
    return clamp(r), clamp(g), clamp(b)


def fmt_age(myr: float) -> str:
    if myr >= 1000:
        return f"{myr / 1000:.3f} Gyr"
    if myr >= 1:
        return f"{myr:.3f} Myr"
    if myr * 1e6 >= 1:
        return f"{myr * 1e6:,.0f} yr".replace(",", " ")
    return "0 yr"


def fmt_dur(myr: float) -> str:
    if myr >= 1000:
        return f"{myr / 1000:.2f} Gyr"
    if myr >= 1:
        return f"{myr:.2f} Myr"
    if myr * 1e3 >= 1:
        return f"{myr * 1e3:.1f} kyr"
    return f"{myr * 1e6:.0f} yr"


def fmt_num(x: float, digits: int = 3) -> str:
    if x == 0:
        return "0"
    a = abs(x)
    if a >= 1e5 or a < 1e-3:
        e = int(math.floor(math.log10(a)))
        m = x / 10 ** e
        sup = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")
        return f"{m:.2f}×10{str(e).translate(sup)}"
    if a >= 100:
        return f"{x:,.0f}".replace(",", " ")
    if a >= 10:
        return f"{x:.1f}"
    return f"{x:.{digits}g}" if a < 1 else f"{x:.2f}"


# Log-scale mass slider: 0 … 1000 ↔ 0.1 … 100 M☉
M_MIN, M_MAX = 0.1, 100.0


def slider_to_mass(v: int) -> float:
    m = M_MIN * (M_MAX / M_MIN) ** (v / 1000.0)
    if m < 1:
        return round(m, 2)
    if m < 10:
        return round(m, 1)
    return round(m)


def mass_to_slider(m: float) -> int:
    m = max(M_MIN, min(M_MAX, m))
    return int(round(1000 * math.log(m / M_MIN) / math.log(M_MAX / M_MIN)))
