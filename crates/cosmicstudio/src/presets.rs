//! Well-known stars with approximate initial (ZAMS) masses from the literature.
//! They are starting points for exploration, not fits to the individual stars.

use serde::Serialize;

#[derive(Clone, Copy, Debug, Serialize)]
pub struct Preset {
    pub key: &'static str,
    pub name: &'static str,
    pub mass: f64,
    pub z: f64,
    pub note: &'static str,
}

pub const PRESETS: &[Preset] = &[
    Preset { key: "proxima", name: "Proxima Centauri", mass: 0.12, z: 0.02, note: "Nearest star; a fully convective red dwarf that will outlive the current universe many times over." },
    Preset { key: "sun", name: "The Sun", mass: 1.0, z: 0.02, note: "4.6 Gyr into a ~11 Gyr main sequence; ends as a carbon–oxygen white dwarf of about 0.55 M☉." },
    Preset { key: "alphacena", name: "α Centauri A", mass: 1.1, z: 0.025, note: "A slightly heavier, metal-rich twin of the Sun." },
    Preset { key: "arcturus", name: "Arcturus", mass: 1.1, z: 0.006, note: "An old, metal-poor red giant of the Galactic thick disc." },
    Preset { key: "sirius", name: "Sirius A", mass: 2.1, z: 0.02, note: "The brightest star in the night sky, an A-type main-sequence star." },
    Preset { key: "vega", name: "Vega", mass: 2.15, z: 0.015, note: "The zero point of the classical magnitude system." },
    Preset { key: "spica", name: "Spica A", mass: 11.0, z: 0.02, note: "A hot B-type star heavy enough to end in a core-collapse supernova." },
    Preset { key: "antares", name: "Antares", mass: 15.0, z: 0.02, note: "A red supergiant in Scorpius, several hundred solar radii across." },
    Preset { key: "betelgeuse", name: "Betelgeuse", mass: 18.0, z: 0.02, note: "The red supergiant shoulder of Orion, expected to explode within ~100 000 years." },
    Preset { key: "rigel", name: "Rigel", mass: 21.0, z: 0.02, note: "A blue supergiant, Orion's brightest star." },
    Preset { key: "etacar", name: "η Carinae A", mass: 100.0, z: 0.02, note: "One of the most massive known stars, losing mass in giant eruptions." },
];

pub fn find(key: &str) -> Option<&'static Preset> {
    let k = key.to_lowercase().replace([' ', '-', '_', 'α', 'η'], "");
    PRESETS.iter().find(|p| p.key == k || p.name.to_lowercase().replace([' ', '-', 'α', 'η'], "") == k)
}
