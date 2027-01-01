# 🌟 CosmicStudio

### *Watch stars being born, live and die — on your desktop, in Python, Rust or JavaScript*

<div align="center">

[![PyPI](https://img.shields.io/pypi/v/cosmicstudio.svg?label=PyPI)](https://pypi.org/project/cosmicstudio/)
[![crates.io](https://img.shields.io/crates/v/cosmicstudio.svg?label=crates.io)](https://crates.io/crates/cosmicstudio)
[![npm](https://img.shields.io/npm/v/cosmicstudio.svg?label=npm)](https://www.npmjs.com/package/cosmicstudio)
![License](https://img.shields.io/badge/license-MIT-blue.svg)
![Python](https://img.shields.io/badge/python-3.9+-blue.svg)

**An interactive journey through the life of a star — from the zero-age main sequence to a white dwarf, a neutron star or a black hole**

[What it is](#-what-is-cosmicstudio) • [Install](#-install) • [The app](#-the-desktop-app) • [CLI](#-the-cosmo-command) • [APIs](#-python-rust-and-javascript) • [The physics](#-the-physics) • [Lives of stars](#-the-lives-of-stars) • [Roadmap](#-roadmap)

</div>

---

## 🎯 What is CosmicStudio?

Every star is a battle between gravity, which wants to crush it, and the pressure of gas heated by nuclear fusion, which holds it up. How long that battle lasts — and how it ends — is decided almost entirely by a single number: **the mass the star is born with.**

CosmicStudio lets you set that number and watch what follows. A red dwarf that smoulders for a hundred billion years. A Sun-like star that swells into a red giant, ignites helium in a flash, climbs the asymptotic giant branch, puffs off a planetary nebula and settles down as an Earth-sized white dwarf. A blue giant of twenty solar masses that burns through its hydrogen in nine million years, becomes a red supergiant wider than the orbit of Mars, and collapses into a neutron star.

**This is not an animation.** Every point of every track is computed by a stellar evolution engine written in Rust, implementing the **Single Stellar Evolution (SSE)** formulae of Hurley, Pols & Tout (2000) — the same analytic fits to detailed stellar models that population-synthesis codes use to evolve millions of stars. It covers **0.1 – 100 M☉**, metallicities **Z = 10⁻⁴ – 0.03**, **16 stellar types**, stellar winds and the masses of the remnants.

The same engine is published three ways:

| | Package | Gives you |
|---|---|---|
| 🐍 | **PyPI** `cosmicstudio` | the desktop app `cosmicstudio`, the `cosmo` CLI and a Python API |
| 🦀 | **crates.io** `cosmicstudio` | the Rust library and the `cosmo` CLI |
| 📦 | **npm** `cosmicstudio` | a WebAssembly build for Node.js and the browser, plus `cosmo` |

---

## 🚀 Install

```bash
pip install cosmicstudio          # desktop app + CLI + Python API
cosmicstudio                      # open the app
cosmicstudio betelgeuse           # …starting from a famous star
```

```bash
cargo install cosmicstudio        # the `cosmo` CLI, built from source
npm install cosmicstudio          # JavaScript / TypeScript, Node ≥ 18 or any modern browser
```

Wheels are built for Linux (x86-64, ARM64), Windows and macOS, for every Python from 3.9 on.

---

## 🖥️ The desktop app

![A red giant in CosmicStudio](https://raw.githubusercontent.com/bayramkotan/CosmicStudio/main/docs/images/red-giant.jpg)

The window is the sky, and the star fills it: a boiling surface in its real colour, drawn live by the Rust engine without needing a graphics card. Even the controls are lit by the star, so they warm up as it turns into a red giant.

**Simple** is for the curious. It tells the star's story in plain words, compares it with the Sun, and names the planets it would swallow. Four guided tours stop at every turning point: the Sun's future, a supernova, the birth of a black hole, and the most patient star.

**Advanced** is for study. It adds exact values, mass, metallicity and wind controls, a zoomable H–R diagram with up to six compared stars, the history of luminosity, radius, temperature and mass, interior profiles, and a table of phases.

- **The ribbon** at the bottom is the star's whole life: its colour at every moment, as thick as the star is wide. Drag along it, or switch it to a true time scale in Advanced.
- **Look inside** cuts the star open to show its core, burning shells and convective layers.
- **The ends are worth waiting for**: a planetary nebula around a white dwarf, a supernova with a spinning pulsar, and a black hole whose light is ray-traced in Schwarzschild spacetime.
- **Famous stars open as they look today**: Betelgeuse as a red supergiant, Rigel as a blue one.
- **English and Turkish**, switched with one click.
- **Create shortcut** in the menu puts CosmicStudio in the application menu and on the desktop.
- Save the picture as PNG and the track as CSV or JSON.

| Look inside | Advanced | Black hole |
|---|---|---|
| ![Cut-away star](https://raw.githubusercontent.com/bayramkotan/CosmicStudio/main/docs/images/inside.jpg) | ![Advanced mode](https://raw.githubusercontent.com/bayramkotan/CosmicStudio/main/docs/images/advanced.jpg) | ![Black hole](https://raw.githubusercontent.com/bayramkotan/CosmicStudio/main/docs/images/black-hole.jpg) |

---

## ⌨️ The `cosmo` command

```text
$ cosmo fate 0.5 1 2 5 8 12 20 40
M₀ [M☉]  main sequence  nuclear life                       fate  remnant [M☉]
───────  ─────────────  ────────────  ─────────────────────────  ────────────
 0.5000    128.762 Gyr   139.494 Gyr         Helium white dwarf         0.363
 1.0000     11.003 Gyr    12.464 Gyr  Carbon–oxygen white dwarf         0.520
 2.0000      1.164 Gyr     1.496 Gyr  Carbon–oxygen white dwarf         0.637
 5.0000    104.016 Myr   121.532 Myr  Carbon–oxygen white dwarf         0.997
 8.0000     37.205 Myr    42.465 Myr    Oxygen–neon white dwarf         1.438
12.0000     17.903 Myr    20.062 Myr               Neutron star         1.462
20.0000      8.819 Myr     9.844 Myr               Neutron star         2.287
40.0000      4.870 Myr     5.473 Myr                 Black hole         9.572
```

```bash
cosmo evolve sun                       # the full life of the Sun, with milestones
cosmo evolve 20 --z 0.004 -f csv -o star20.csv
cosmo phases betelgeuse                # how long each phase lasts
cosmo zams 0.1 1 10 100                # zero-age main-sequence L, R, Teff, spectral type, lifetime
cosmo interior 1 --poly 3              # Eddington standard model of the Sun
cosmo polytrope 1.5                    # Lane–Emden ξ₁, ρc/ρ̄ …
cosmo presets                          # the famous stars you can use by name
cosmo gui sirius                       # open the app (Python install)
cosmo shortcut                         # add an icon to the menu and the desktop
```

Every command takes `-f table|csv|json` and `-o FILE`; `evolve`, `phases` and `fate` also take `--z`, `--eta` (wind efficiency) and `--until MYR`.

---

## 🧩 Python, Rust and JavaScript

**Python**

```python
import cosmicstudio as cs

sun = cs.evolve(1.0)                       # Z = 0.02 by default
print(sun.fate.name)                       # Carbon–oxygen white dwarf
print(sun.main_sequence_lifetime)          # 11003.1  (Myr)
print(sun.at(4600).luminosity)             # 0.96 L☉ — the Sun today

for p in sun.phases:
    print(f"{p.name:30} {p.duration:10.1f} Myr")

import pandas as pd                        # optional
df = pd.DataFrame(sun.columns())
cs.evolve(25, z=0.001).to_csv("star25.csv")
```

**Rust**

```rust
use cosmicstudio::{evolve, Options, Phase};

let t = evolve(20.0, &Options { z: 0.02, ..Default::default() });
assert_eq!(t.fate(), Phase::NeutronStar);
for e in &t.events {
    println!("{:>10.3} Myr  {}", e.t, e.label);
}
```

**JavaScript / TypeScript**

```js
import { init, evolve, zams } from "cosmicstudio";

await init();                              // loads the WebAssembly (no-op in Node)
const star = evolve(1.0, { z: 0.02 });
console.log(star.mainSequenceLifetime);    // 11003.1
console.log(zams(5).spectral_type);        // "B3"
```

```bash
npx -p cosmicstudio cosmo fate 1 20 40
```

---

## 🔬 The physics

### The engine: Single Stellar Evolution

Detailed stellar-evolution codes solve the four structure equations — mass conservation, hydrostatic equilibrium, energy generation and energy transport — on a grid of shells, coupled to nuclear networks, opacity tables and an equation of state, one small time step after another. Pols et al. (1998) ran such a code over a grid of masses and metallicities; **Hurley, Pols & Tout (2000)** then fitted the results with analytic formulae for luminosity, radius, core mass and the duration of every phase.

CosmicStudio implements those formulae in full:

- **Zero-age main sequence** luminosity and radius of Tout et al. (1996), accurate to a few per cent from 0.1 to 100 M☉.
- **Main sequence** with the hook that convective-core stars make at core hydrogen exhaustion; **Hertzsprung gap**; **first giant branch** on the core-mass–luminosity relation; **core helium burning** including the horizontal branch and the blue loops of massive stars; **early and thermally pulsing AGB**; **naked helium stars** (Wolf–Rayet–like) when an envelope is lost.
- **Winds**: Nieuwenhuijzen & de Jager (1990) for luminous stars, Reimers (1975) on the giant branches, Vassiliadis & Wood (1993) superwinds on the AGB, Hamann & Koesterke (1998) for helium stars, and an LBV-like term beyond the Humphreys–Davidson limit. Mass loss feeds back on the evolution (rejuvenation on the main sequence and in the gap).
- **Remnants**: helium, carbon–oxygen and oxygen–neon white dwarfs with Mestel cooling; neutron stars and black holes with the core-collapse masses of Belczynski et al. (2002), including fallback; no remnant after carbon deflagration.
- **Convective envelopes** (mass and depth) from Hurley, Tout & Pols (2002), used in the app's cut-away.

### The interior: polytropes

For the interior view the engine integrates the **Lane–Emden equation** (RK4) and builds **Eddington's standard model** (n = 3) scaled to the star's mass and radius, with ideal gas plus radiation pressure, and textbook **pp-chain, CNO and triple-alpha** energy-generation rates. For the young Sun this gives T_c ≈ 1.35 × 10⁷ K, ρ_c ≈ 107 g cm⁻³ and a fusion luminosity within about 30 % of the surface value — a good physical picture, not a replacement for a full structure code.

### The 16 stellar types

| k | Type | k | Type |
|---|---|---|---|
| 0 | fully convective main sequence (red dwarf) | 8 | naked helium Hertzsprung gap |
| 1 | main sequence | 9 | naked helium giant |
| 2 | Hertzsprung gap | 10 | helium white dwarf |
| 3 | red giant branch | 11 | carbon–oxygen white dwarf |
| 4 | core helium burning | 12 | oxygen–neon white dwarf |
| 5 | early asymptotic giant branch | 13 | neutron star |
| 6 | thermally pulsing AGB | 14 | black hole |
| 7 | naked helium main sequence (Wolf–Rayet) | 15 | no remnant |

---

## 🌌 The lives of stars

#### 🔴 Red dwarfs (0.1 – 0.5 M☉) — *the patient ones*

Fully convective, they stir fresh hydrogen into their cores for **hundreds of billions to trillions of years** — far longer than the 13.8-billion-year age of the Universe. Not one has died yet. *Proxima Centauri, the nearest star, is one of them.*

#### 🟡 Sun-like stars (0.5 – 2 M☉) — *the planetary-nebula makers*

```
Main sequence  →  Hertzsprung gap  →  Red giant  →  Helium flash  →  Horizontal branch  →  AGB  →  White dwarf
   11.0 Gyr           0.58 Gyr          0.74 Gyr                         0.13 Gyr           5 Myr    forever
```

The Sun is **4.6 billion years** into an **11-billion-year** main sequence, slowly brightening. When the core runs out of hydrogen it will swell to **~190 R☉ and ~2 700 L☉** at the tip of the red giant branch — engulfing Mercury and Venus — lose a quarter of its mass in winds, ignite helium, and finally puff its envelope into a planetary nebula, leaving a **0.52 M☉ carbon–oxygen white dwarf** the size of the Earth.

#### ⚪ Intermediate-mass stars (2 – 8 M☉) — *the white-dwarf factories*

Faster and hotter — *Sirius and Vega* live only about a billion years — they too end as white dwarfs, heavier the heavier the star: 0.64 M☉ from 2 M☉, 1.0 M☉ from 5 M☉, and near the 1.44 M☉ Chandrasekhar limit from the super-AGB stars around 8 M☉, whose cores are oxygen and neon.

#### 🔵 Massive stars (8 – 25 M☉) — *the supernovae*

```
Main sequence (9 Myr)  →  Red supergiant (1 Myr)  →  Core collapse  →  SUPERNOVA  →  Neutron star
```

They burn through everything up to iron in a few million years. A 20 M☉ star spends 8.8 Myr on the main sequence and about a million years as a supergiant that swells to ~1 500 R☉ (7 AU) before its iron core collapses into a **neutron star** of about 1.4 – 2.3 M☉ and 10 km radius. *Betelgeuse, Antares and Rigel are on this road; Spica will follow.*

#### ⚫ The most massive stars (> 25 M☉) — *the black-hole factories*

Their cores are too heavy for any pressure to stop the collapse: they leave **black holes** of 5 – 10 M☉ (heavier at low metallicity, where winds are weaker). Before that they shed much of their mass in winds and giant eruptions — like *η Carinae*.

#### 🧪 Metallicity matters

Stars made of purer hydrogen and helium are more compact, hotter and shorter-lived: at Z = 0.001 a solar-mass star leaves the main sequence after **6.2 Gyr** instead of 11, and a 20 M☉ star becomes a **black hole** instead of a neutron star.

### Temperature and colour

| Temperature | Colour | Spectral type | Example |
|---|---|---|---|
| 40 000 K | electric blue | O | Mintaka (Orion's Belt) |
| 20 000 K | blue-white | B | Rigel |
| 10 000 K | white | A | Sirius, Vega |
| 7 000 K | yellow-white | F | Procyon |
| 5 800 K | yellow | G | **the Sun** |
| 4 300 K | orange | K | Arcturus |
| 3 300 K | red | M | Betelgeuse |

*CosmicStudio colours every star like a blackbody at its surface temperature, slightly saturated so that types can be told apart.*

---

## 🎓 For teaching and learning

- Read the **H–R diagram** by watching a star move across it.
- See why **mass decides fate** — pin a 1, 3, 12 and 40 M☉ star and compare.
- Feel **timescales** from kyr to Tyr: the same star spends 88 % of its life on the main sequence and a few hundred thousand years on the thermally pulsing AGB.
- Connect the theory to **real stars** in the night sky.
- Export tracks to continue in a notebook or a spreadsheet.

---

## ⚖️ Accuracy and limits

SSE reproduces the detailed models it was fitted to within about 5 % in luminosity and radius over most of its range. It describes **single, non-rotating stars**: no binary mass transfer, no mergers, no rotational mixing, no pair-instability supernovae. Masses above 100 M☉ are extrapolated. Remnant cooling and the interior polytropes are textbook approximations. For research-grade work use MESA, the Geneva or PARSEC models — CosmicStudio is built to explore and to explain.

---

## 🗺️ Roadmap

- [ ] Binary stars: Roche-lobe overflow, common envelopes, mergers (the BSE extension of SSE)
- [ ] Stellar populations and clusters: isochrones and the H–R diagram of a whole cluster
- [ ] Nucleosynthesis view: which elements each phase makes and returns to the Galaxy
- [ ] A browser version of the app on the WebAssembly engine
- [ ] Video export of a star's life

---

## 📚 References

- J. R. Hurley, O. R. Pols & C. A. Tout (2000), *Comprehensive analytic formulae for stellar evolution as a function of mass and metallicity*, MNRAS 315, 543
- C. A. Tout, O. R. Pols, P. P. Eggleton & Z. Han (1996), *Zero-age main-sequence radii and luminosities as analytic functions of mass and metallicity*, MNRAS 281, 257
- O. R. Pols, K.-P. Schröder, J. R. Hurley, C. A. Tout & P. P. Eggleton (1998), MNRAS 298, 525
- J. R. Hurley, C. A. Tout & O. R. Pols (2002), MNRAS 329, 897
- K. Belczynski, V. Kalogera & T. Bulik (2002), ApJ 572, 407
- R. Kippenhahn, A. Weigert & A. Weiss (2012), *Stellar Structure and Evolution*, Springer
- S. Chandrasekhar (1939), *An Introduction to the Study of Stellar Structure*

---

## ⚖️ License

**MIT** — free for homework, teaching, research and fun. The bundled Encode Sans fonts are under the SIL Open Font License.

## 👨‍💻 Author

**Bayram Kotan** · [GitHub](https://github.com/bayramkotan)

---

<div align="center">

### ⭐ If you enjoyed CosmicStudio, give it a star!

*Made for everyone who has ever looked up at the night sky and wondered…*

**"What are stars made of? How do they shine? How do they die?"**

*Now you can find out.*

</div>
