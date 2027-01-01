//! Single Stellar Evolution (SSE) — a Rust implementation of the analytic
//! evolution formulae of Hurley, Pols & Tout (2000, MNRAS 315, 543), covering
//! 0.1–100 M☉ and 1e-4 ≤ Z ≤ 0.03 from the ZAMS to the final remnant.

pub mod coeffs;
pub mod funcs;
pub mod hrdiag;
pub mod star;
pub mod wind;
pub mod zcnsts;

pub use hrdiag::{hrdiag, StarState, MXNS};
pub use star::{star, StarTimes, MCH};
pub use zcnsts::Metallicity;
