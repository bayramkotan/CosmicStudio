"""Small helpers shared by the widgets."""
from __future__ import annotations

import math
from typing import Tuple


def blackbody(teff: float) -> Tuple[int, int, int]:
    """Approximate sRGB colour of a blackbody, saturated like the star portraits."""
    t = max(1000.0, min(40000.0, teff)) / 100.0
    r = 255.0 if t <= 66 else 329.698727446 * (t - 60) ** -0.1332047592
    g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * (t - 60) ** -0.0755148492
    if t >= 66:
        b = 255.0
    elif t <= 19:
        b = 0.0
    else:
        b = 138.5177312231 * math.log(t - 10) - 305.0447927307
    return tuple(int(255 * (max(0.0, min(255.0, v)) / 255) ** 1.5) for v in (r, g, b))


# Log-scale mass slider: 0 … 1 ↔ 0.1 … 100 M☉
M_MIN, M_MAX = 0.1, 100.0


def slider_to_mass(v: float) -> float:
    m = M_MIN * (M_MAX / M_MIN) ** v
    return round(m, 2) if m < 1 else round(m, 1) if m < 10 else float(round(m))


def mass_to_slider(m: float) -> float:
    m = max(M_MIN, min(M_MAX, m))
    return math.log(m / M_MIN) / math.log(M_MAX / M_MIN)
