# cosmicstudio

Stellar evolution in Rust: the full life of a star from the zero-age main sequence to a helium, carbon–oxygen or
oxygen–neon white dwarf, a neutron star or a black hole, with the analytic **Single Stellar Evolution (SSE)**
formulae of Hurley, Pols & Tout (2000, MNRAS 315, 543) — 0.1–100 M☉, Z = 10⁻⁴–0.03, 16 stellar types, winds
and remnant masses — plus Lane–Emden polytropes, Eddington's standard model and pp / CNO / triple-alpha rates.

```rust
use cosmicstudio::{evolve, zams, Options, Phase};

let sun = evolve(1.0, &Options::default());
assert_eq!(sun.fate(), Phase::CarbonOxygenWhiteDwarf);
println!("main sequence: {:.0} Myr", sun.main_sequence_lifetime().unwrap());
for p in sun.phases() {
    println!("{:<6} {:>12.3} Myr", p.code, p.duration);
}
let z = zams(5.0, 0.02);
println!("{} L☉, {} K, {}", z.luminosity, z.teff, z.spectral_type);
```

The crate also installs the `cosmo` command-line tool:

```bash
cargo install cosmicstudio
cosmo fate 0.5 1 2 5 8 12 20 40
cosmo evolve sun -f csv -o sun.csv
cosmo interior 1 --poly 3
cosmo shell                # type commands one after another
cosmo shortcut             # an icon that opens the shell
```

The same engine powers the CosmicStudio desktop app (`pip install cosmicstudio`) and the WebAssembly package
(`npm install cosmicstudio`). See <https://github.com/bayramkotan/CosmicStudio>.

License: MIT.
