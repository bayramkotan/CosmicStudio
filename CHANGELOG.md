# Changelog

## [0.0.2] — 2027-01-01

### Desktop app, redesigned
- The star fills the window: a multi-threaded software renderer in Rust draws boiling surfaces, starspots, cut-away
  interiors, planetary nebulae, supernovae, pulsars and a ray-traced black hole. No graphics driver is needed, and the
  resolution adapts to the speed of the machine.
- Simple mode (plain-language story, comparisons with the Sun, guided tours) and Advanced mode (values, controls, data).
- The life ribbon: colour and width of the star over its whole life, with an optional true time scale.
- The interface takes its colour from the star on screen.
- English and Turkish.
- Famous stars open as they look today.
- H–R diagram: tracks in the star's own colours, wheel zoom, drag to pan, double-click to reset.
- Reduce motion, full screen, save picture.

### Shortcuts
- "Create shortcut" in the app and `cosmo shortcut [remove]` in the Python, Rust and npm packages (Linux, Windows, macOS).
- `cosmo shell`, an interactive prompt, in the Rust and npm packages.

### Fixed
- Neutron stars are described as about 20 km across, matching the radius used by the engine.

### Release
- GitHub Actions moved to Node 24 versions.

## [0.0.1] — 2027-01-01

First release of the rebuilt CosmicStudio.

### Engine (Rust, `cosmicstudio` crate)
- Full Single Stellar Evolution (Hurley, Pols & Tout 2000): ZAMS (Tout et al. 1996), main sequence with hook,
  Hertzsprung gap, giant branch, core helium burning, early and thermally pulsing AGB, naked helium stars,
  white dwarfs, neutron stars and black holes; 0.1–100 M☉, Z = 1e-4–0.03.
- Winds (Nieuwenhuijzen & de Jager, Reimers, Vassiliadis & Wood, Hamann & Koesterke, LBV) with rejuvenation.
- Belczynski et al. (2002) neutron-star / black-hole masses; Mestel white-dwarf cooling.
- Convective envelope mass and depth (Hurley, Tout & Pols 2002).
- Adaptive time steps with radius-jump control; phase spans, milestones, interpolation and resampling.
- Lane–Emden polytropes, Eddington standard model, pp / CNO / triple-alpha energy generation.
- Famous-star presets, spectral types, blackbody colours.
- `cosmo` CLI: evolve, phases, fate, zams, interior, polytrope, presets, types.

### Desktop app and Python package (`pip install cosmicstudio`)
- New PySide6 interface: live H–R diagram, cut-away star view with remnant portraits, phase timeline and
  playback, history charts, interior profiles, phase table, comparison of up to six tracks, metallicity and
  wind controls, CSV / JSON / PNG export.
- Python API (`cosmicstudio.evolve`, `zams`, `interior`, `polytrope`, `presets`) and the `cosmo` CLI.

### JavaScript (`npm install cosmicstudio`)
- WebAssembly build for Node.js and browsers with TypeScript types and a `cosmo` CLI.

### Replaced
- The parametric 1.0.0 prototype from February 2026 (its fixed-ratio tracks are gone).
