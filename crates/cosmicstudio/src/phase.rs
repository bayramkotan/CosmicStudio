//! Stellar types of Hurley et al. (2000) and human-readable metadata.

use serde::Serialize;

/// The 16 stellar types (k = 0 … 15) used throughout the engine.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Phase {
    LowMassMainSequence,
    MainSequence,
    HertzsprungGap,
    FirstGiantBranch,
    CoreHeliumBurning,
    EarlyAgb,
    ThermallyPulsingAgb,
    NakedHeliumMainSequence,
    NakedHeliumHertzsprungGap,
    NakedHeliumGiantBranch,
    HeliumWhiteDwarf,
    CarbonOxygenWhiteDwarf,
    OxygenNeonWhiteDwarf,
    NeutronStar,
    BlackHole,
    MasslessRemnant,
}

impl Phase {
    pub const ALL: [Phase; 16] = [
        Phase::LowMassMainSequence,
        Phase::MainSequence,
        Phase::HertzsprungGap,
        Phase::FirstGiantBranch,
        Phase::CoreHeliumBurning,
        Phase::EarlyAgb,
        Phase::ThermallyPulsingAgb,
        Phase::NakedHeliumMainSequence,
        Phase::NakedHeliumHertzsprungGap,
        Phase::NakedHeliumGiantBranch,
        Phase::HeliumWhiteDwarf,
        Phase::CarbonOxygenWhiteDwarf,
        Phase::OxygenNeonWhiteDwarf,
        Phase::NeutronStar,
        Phase::BlackHole,
        Phase::MasslessRemnant,
    ];

    pub fn from_kw(kw: i32) -> Phase {
        Phase::ALL[kw.clamp(0, 15) as usize]
    }

    pub fn kw(self) -> i32 {
        self as i32
    }

    /// Short code used in tables (MS, HG, GB, CHeB, EAGB, TPAGB, HeMS, …).
    pub fn code(self) -> &'static str {
        [
            "MS*", "MS", "HG", "GB", "CHeB", "EAGB", "TPAGB", "HeMS", "HeHG", "HeGB", "HeWD", "COWD", "ONeWD", "NS", "BH",
            "—",
        ][self as usize]
    }

    pub fn name(self) -> &'static str {
        [
            "Fully convective main sequence",
            "Main sequence",
            "Hertzsprung gap",
            "Red giant branch",
            "Core helium burning",
            "Early asymptotic giant branch",
            "Thermally pulsing AGB",
            "Naked helium star",
            "Naked helium Hertzsprung gap",
            "Naked helium giant",
            "Helium white dwarf",
            "Carbon–oxygen white dwarf",
            "Oxygen–neon white dwarf",
            "Neutron star",
            "Black hole",
            "No remnant",
        ][self as usize]
    }

    /// Turkish name, for the Turkish interface.
    pub fn name_tr(self) -> &'static str {
        [
            "Tamamen konvektif anakol",
            "Anakol",
            "Hertzsprung boşluğu",
            "Kırmızı dev kolu",
            "Çekirdekte helyum yanması",
            "Erken asimptotik dev kolu",
            "Termal atımlı AGB",
            "Çıplak helyum yıldızı",
            "Çıplak helyum Hertzsprung boşluğu",
            "Çıplak helyum devi",
            "Helyum beyaz cüce",
            "Karbon–oksijen beyaz cüce",
            "Oksijen–neon beyaz cüce",
            "Nötron yıldızı",
            "Kara delik",
            "Kalıntı yok",
        ][self as usize]
    }

    pub fn is_remnant(self) -> bool {
        self.kw() >= 10
    }

    pub fn is_nuclear_burning(self) -> bool {
        self.kw() <= 9
    }

    /// One-sentence description of what happens physically in this phase.
    pub fn description(self) -> &'static str {
        [
            "A red dwarf: the whole star convects, mixing fresh hydrogen into the core, so it burns almost all of it over trillions of years.",
            "Hydrogen fuses to helium in the core (pp chain in low-mass stars, CNO cycle above ~1.3 M☉); the star slowly brightens.",
            "Core hydrogen is exhausted; the helium core contracts while the envelope swells and cools on a thermal timescale.",
            "A hydrogen-burning shell surrounds an inert helium core; a deep convective envelope makes the star a luminous red giant.",
            "Helium fuses to carbon and oxygen in the core via the triple-alpha process (horizontal branch / blue loop).",
            "Helium is exhausted in the core; helium-shell burning drives the star up the asymptotic giant branch.",
            "Hydrogen and helium shells ignite alternately in thermal pulses while strong winds strip the envelope.",
            "The hydrogen envelope is gone; a Wolf-Rayet-like star burns helium in its exposed core.",
            "The exposed helium star has exhausted central helium and expands.",
            "The exposed helium star is a giant burning helium in a shell.",
            "A degenerate helium core that never ignited helium, cooling for the rest of time.",
            "A degenerate carbon–oxygen core, the fate of most stars, slowly cooling and fading.",
            "A massive degenerate oxygen–neon core left by a super-AGB star.",
            "A collapsed core of neutron-degenerate matter, about 12 km across, born in a supernova.",
            "The core collapsed beyond any known pressure support into a black hole.",
            "The star was completely disrupted; nothing is left behind.",
        ][self as usize]
    }

    /// RGB colour used consistently by every front end.
    pub fn color(self) -> &'static str {
        [
            "#e7735a", "#f2b84b", "#f08a4b", "#e55b4d", "#c76bd6", "#8f6bdc", "#6f7ff0", "#4cc4e0", "#43b5a8", "#3fa27d",
            "#b8c4d8", "#dde6f5", "#aab8ff", "#7ee0ff", "#5b5f73", "#444857",
        ][self as usize]
    }
}

/// Morgan–Keenan spectral class letter with subclass for an effective temperature.
pub fn spectral_type(teff: f64) -> String {
    // Boundaries (K) of O5…M9 following Pecaut & Mamajek (2013), coarse subclasses.
    const TABLE: &[(f64, &str)] = &[
        (41400.0, "O5"),
        (35000.0, "O8"),
        (31500.0, "B0"),
        (26000.0, "B1"),
        (20600.0, "B2"),
        (17000.0, "B3"),
        (14500.0, "B5"),
        (12500.0, "B7"),
        (10700.0, "B9"),
        (9700.0, "A0"),
        (8840.0, "A2"),
        (8270.0, "A5"),
        (7500.0, "A8"),
        (7220.0, "F0"),
        (6810.0, "F3"),
        (6510.0, "F5"),
        (6170.0, "F8"),
        (5920.0, "G0"),
        (5770.0, "G2"),
        (5490.0, "G5"),
        (5280.0, "G8"),
        (5170.0, "K0"),
        (4830.0, "K2"),
        (4440.0, "K5"),
        (4050.0, "K7"),
        (3850.0, "M0"),
        (3560.0, "M2"),
        (3210.0, "M4"),
        (2860.0, "M6"),
        (2500.0, "M8"),
    ];
    if teff <= 0.0 {
        return "—".to_string();
    }
    for &(t, s) in TABLE {
        if teff >= t {
            return s.to_string();
        }
    }
    "M9".to_string()
}

/// Approximate sRGB colour of a blackbody at `teff` (Tanner Helland fit, 1000–40000 K).
pub fn blackbody_rgb(teff: f64) -> (u8, u8, u8) {
    let t = teff.clamp(1000.0, 40000.0) / 100.0;
    let r = if t <= 66.0 { 255.0 } else { 329.698727446 * (t - 60.0).powf(-0.1332047592) };
    let g = if t <= 66.0 { 99.4708025861 * t.ln() - 161.1195681661 } else { 288.1221695283 * (t - 60.0).powf(-0.0755148492) };
    let b = if t >= 66.0 {
        255.0
    } else if t <= 19.0 {
        0.0
    } else {
        138.5177312231 * (t - 10.0).ln() - 305.0447927307
    };
    (r.clamp(0.0, 255.0) as u8, g.clamp(0.0, 255.0) as u8, b.clamp(0.0, 255.0) as u8)
}
