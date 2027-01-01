//! # CosmicStudio
//!
//! Stellar evolution for everyone: the full life of a star from the zero-age
//! main sequence to its white dwarf, neutron star or black hole, computed with
//! the analytic Single Stellar Evolution (SSE) formulae of Hurley, Pols & Tout
//! (2000), plus polytropic interiors and nuclear energy-generation rates.
//!
//! ```
//! use cosmicstudio::{evolve, Options};
//! let track = evolve(1.0, &Options::default());
//! assert_eq!(track.fate().code(), "COWD");
//! ```

pub mod evolve;
pub mod phase;
pub mod presets;
pub mod render;
pub mod sse;
pub mod structure;

pub use evolve::{evolve, zams, Event, Options, PhaseSpan, Sample, Track, Zams};
pub use phase::{blackbody_rgb, spectral_type, Phase};
pub use presets::{Preset, PRESETS};
pub use structure::{interior, lane_emden, Polytrope, Profile};

/// Library version.
pub const VERSION: &str = env!("CARGO_PKG_VERSION");
