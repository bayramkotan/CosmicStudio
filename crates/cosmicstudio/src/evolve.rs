//! Time integration of a single star from the ZAMS to its remnant.

use serde::Serialize;

use crate::phase::{spectral_type, Phase};
use crate::sse::wind::{deltat, mlwind};
use crate::sse::{hrdiag, star, Metallicity, StarState};

/// Settings for [`evolve`].
#[derive(Clone, Debug)]
pub struct Options {
    /// Metal mass fraction Z (1e-4 … 0.03). The Sun is ≈ 0.014–0.02.
    pub z: f64,
    /// Stop at this physical age (Myr). `None` evolves until the remnant has formed
    /// and then follows its cooling for `remnant_time`.
    pub t_end: Option<f64>,
    /// Time (Myr) to follow a remnant after it forms when `t_end` is `None`.
    pub remnant_time: f64,
    /// Reimers mass-loss efficiency η (0 switches all winds off).
    pub neta: f64,
    /// Safety cap on the number of integration steps.
    pub max_steps: usize,
}

impl Default for Options {
    fn default() -> Self {
        Options { z: 0.02, t_end: None, remnant_time: 2000.0, neta: 0.5, max_steps: 200_000 }
    }
}

/// One point along the track.
#[derive(Clone, Debug, Serialize)]
pub struct Sample {
    /// Physical age since the ZAMS (Myr).
    pub t: f64,
    /// Stellar type k.
    pub kw: i32,
    /// Current mass (M☉).
    pub mass: f64,
    /// Core mass (M☉).
    pub core_mass: f64,
    /// Radius (R☉).
    pub radius: f64,
    /// Luminosity (L☉).
    pub luminosity: f64,
    /// Effective temperature (K).
    pub teff: f64,
    /// Core radius (R☉).
    pub core_radius: f64,
    /// Mass in the convective envelope (M☉).
    pub envelope_mass: f64,
    /// Depth of the convective envelope (R☉).
    pub envelope_depth: f64,
    /// Wind mass-loss rate (M☉/yr).
    pub mdot: f64,
}

impl Sample {
    pub fn phase(&self) -> Phase {
        Phase::from_kw(self.kw)
    }
    pub fn log_l(&self) -> f64 {
        self.luminosity.max(1e-12).log10()
    }
    pub fn log_teff(&self) -> f64 {
        self.teff.max(1.0).log10()
    }
    pub fn spectral_type(&self) -> String {
        spectral_type(self.teff)
    }
}

/// A transition between two stellar types.
#[derive(Clone, Debug, Serialize)]
pub struct Event {
    pub t: f64,
    pub index: usize,
    pub from: i32,
    pub to: i32,
    /// Short English label such as "Helium ignition" or "Core-collapse supernova".
    pub label: String,
}

/// Time spent in one stellar type.
#[derive(Clone, Debug, Serialize)]
pub struct PhaseSpan {
    pub kw: i32,
    pub code: String,
    pub name: String,
    pub start: f64,
    pub end: f64,
    pub duration: f64,
    pub start_index: usize,
    pub end_index: usize,
}

/// The evolution of one star.
#[derive(Clone, Debug, Serialize)]
pub struct Track {
    pub initial_mass: f64,
    pub z: f64,
    pub samples: Vec<Sample>,
    pub events: Vec<Event>,
}

fn event_label(from: i32, to: i32) -> &'static str {
    match (from, to) {
        (0 | 1, 2) => "Core hydrogen exhausted",
        (2, 3) => "Base of the giant branch",
        (2 | 3, 4) => "Helium ignition",
        (4, 5) => "Core helium exhausted",
        (5, 6) => "Thermal pulses begin",
        (_, 7) => "Envelope stripped — helium star",
        (7, 8) => "Helium exhausted in the helium star",
        (8, 9) => "Helium giant",
        (f, 10) if f <= 9 => "Helium white dwarf formed",
        (f, 11) if f <= 9 => "Planetary nebula — CO white dwarf",
        (f, 12) if f <= 9 => "Super-AGB end — ONe white dwarf",
        (f, 13) if f <= 9 => "Core-collapse supernova — neutron star",
        (f, 14) if f <= 9 => "Core collapse — black hole",
        (f, 15) if f <= 9 => "Thermonuclear disruption — no remnant",
        (12, 13) => "Accretion-induced collapse",
        (13, 14) => "Neutron star collapses to a black hole",
        _ => "Phase change",
    }
}

fn sample_from(s: &StarState, t: f64, mdot: f64) -> Sample {
    Sample {
        t,
        kw: s.kw,
        mass: s.mt,
        core_mass: s.mc,
        radius: s.r,
        luminosity: s.lum,
        teff: s.teff(),
        core_radius: s.rc,
        envelope_mass: s.menv,
        envelope_depth: s.renv,
        mdot,
    }
}

/// Evolve a star of initial mass `mass` (M☉, clamped to 0.08–150).
pub fn evolve(mass: f64, opts: &Options) -> Track {
    let mass = mass.clamp(0.08, 150.0);
    let z = Metallicity::new(opts.z);
    let mut s = StarState::new(&z, mass);
    let mut tphys = 0.0f64;
    let mut epoch = 0.0f64;
    let mut prev_dt = 0.0f64;
    let mut samples: Vec<Sample> = Vec::new();
    let mut events = Vec::new();
    let mut remnant_since: Option<f64> = None;
    let t_stop = |rem: Option<f64>| -> f64 {
        match (opts.t_end, rem) {
            (Some(t), _) => t,
            (None, Some(tr)) => tr + opts.remnant_time,
            (None, None) => 1.0e7,
        }
    };

    let mdot0 = mlwind(s.kw, s.lum, s.r, s.mt, s.mc, z.z, opts.neta);
    samples.push(sample_from(&s, 0.0, mdot0));

    let mut step = 0usize;
    while step < opts.max_steps {
        step += 1;
        // ---- choose the step
        let (dt, dtr) = deltat(s.kw, s.aj, &s.t, prev_dt);
        prev_dt = dt;
        let mut dtry = dt.max(1.0e-7 * s.aj);
        let crossing = dtr - dtry <= 1.0e-10 && s.kw <= 9;
        if crossing {
            dtry = dtr.max(0.0) + 1.0e-6 * s.aj.max(1.0e-3);
        } else {
            dtry = dtry.min(dtr.max(1.0e-9));
        }
        let limit = t_stop(remnant_since) - tphys;
        if limit <= 1.0e-9 {
            break;
        }
        dtry = dtry.min(limit);
        if opts.t_end.is_some() && dtry >= limit {
            dtry = limit;
        }

        // ---- integrate the step; shrink it if the radius jumps by more than 10 %
        let saved = (s.clone(), tphys, epoch);
        let mut attempt = 0;
        let (new_s, new_t, new_epoch, mdot) = loop {
            let (mut st, mut tp, mut ep) = saved.clone();
            let dtm_try = dtry;
            let rate = mlwind(st.kw, st.lum, st.r, st.mt, st.mc, z.z, opts.neta);
            let mut dms = if opts.neta > 0.0 { rate * 1.0e6 * dtm_try } else { 0.0 };
            let mut dtm_eff = dtm_try;
            if st.kw < 10 {
                let dml = st.mt - st.mc;
                if dml < dms && dms > 0.0 {
                    dtm_eff *= dml / dms;
                    dms = dml;
                }
            }
            if dms > 0.01 * st.mt {
                dtm_eff = 0.01 * st.mt * dtm_eff / dms;
                dms = 0.01 * st.mt;
            }
            if dms > 1.0e-14 {
                st.mt -= dms;
                if st.kw <= 2 || st.kw == 7 {
                    let m0 = st.mass;
                    let ajhold = tp - ep;
                    let tmold = st.t.tm;
                    let tbgold = st.t.tscls[1];
                    st.mass = st.mt;
                    star(&z, st.kw, st.mass, st.mt, &mut st.t);
                    if st.kw == 2 {
                        if st.t.gb[9] < st.mc || m0 > z.zpars[3] {
                            st.mass = m0;
                        } else {
                            let e = st.t.tm + (st.t.tscls[1] - st.t.tm) * (ajhold - tmold) / (tbgold - tmold);
                            ep = tp - e;
                        }
                    } else {
                        ep = tp - ajhold * st.t.tm / tmold;
                    }
                }
            }
            tp += dtm_eff;
            st.aj = tp - ep;
            let kw_before = st.kw;
            star(&z, st.kw, st.mass, st.mt, &mut st.t);
            let r_before = saved.0.r;
            hrdiag(&z, &mut st);
            // A transition may reset the age of the new sequence.
            if st.kw != kw_before || (st.aj - (tp - ep)).abs() > 1.0e-12 {
                ep = tp - st.aj;
            }
            let dr = (st.r - r_before).abs();
            let jump = st.kw == kw_before && st.kw <= 9 && dr > 0.1 * r_before.max(1e-6);
            if jump && attempt < 24 && dtm_eff > 1.0e-7 * saved.0.aj.max(1e-3) && !crossing {
                attempt += 1;
                dtry = (0.09 * r_before.max(st.r) * dtm_eff / dr).min(0.5 * dtm_eff);
                continue;
            }
            break (st, tp, ep, rate);
        };
        let kw_old = s.kw;
        s = new_s;
        tphys = new_t;
        epoch = new_epoch;
        let mdot_now = mlwind(s.kw, s.lum, s.r, s.mt, s.mc, z.z, opts.neta).max(0.0);
        let _ = mdot;
        samples.push(sample_from(&s, tphys, if s.kw >= 10 { 0.0 } else { mdot_now }));
        if s.kw != kw_old {
            events.push(Event {
                t: tphys,
                index: samples.len() - 1,
                from: kw_old,
                to: s.kw,
                label: event_label(kw_old, s.kw).to_string(),
            });
        }
        if s.kw >= 10 && remnant_since.is_none() {
            remnant_since = Some(tphys);
        }
        if s.kw == 15 {
            break;
        }
    }
    Track { initial_mass: mass, z: z.z, samples, events }
}

impl Track {
    pub fn final_sample(&self) -> &Sample {
        self.samples.last().expect("track has at least one sample")
    }

    /// Final stellar type (the remnant if one formed).
    pub fn fate(&self) -> Phase {
        self.final_sample().phase()
    }

    /// Main-sequence lifetime (Myr): time of the first transition off types 0/1.
    pub fn main_sequence_lifetime(&self) -> Option<f64> {
        self.events.iter().find(|e| e.from <= 1).map(|e| e.t)
    }

    /// Consecutive spans of equal stellar type.
    pub fn phases(&self) -> Vec<PhaseSpan> {
        let mut out = Vec::new();
        if self.samples.is_empty() {
            return out;
        }
        let mut start = 0usize;
        for i in 1..=self.samples.len() {
            let boundary = i == self.samples.len() || self.samples[i].kw != self.samples[start].kw;
            if boundary {
                let end = if i == self.samples.len() { i - 1 } else { i };
                let p = self.samples[start].phase();
                let (t0, t1) = (self.samples[start].t, self.samples[end].t);
                out.push(PhaseSpan {
                    kw: p.kw(),
                    code: p.code().to_string(),
                    name: p.name().to_string(),
                    start: t0,
                    end: t1,
                    duration: t1 - t0,
                    start_index: start,
                    end_index: end,
                });
                start = i;
            }
        }
        out
    }

    /// Linear interpolation of the track at physical age `t` (Myr).
    pub fn at(&self, t: f64) -> Sample {
        let s = &self.samples;
        if t <= s[0].t {
            return s[0].clone();
        }
        if t >= s[s.len() - 1].t {
            return s[s.len() - 1].clone();
        }
        let i = s.partition_point(|x| x.t <= t);
        let (a, b) = (&s[i - 1], &s[i]);
        if a.kw != b.kw {
            return a.clone();
        }
        let f = (t - a.t) / (b.t - a.t);
        let lerp = |x: f64, y: f64| x + f * (y - x);
        let lerpl = |x: f64, y: f64| {
            if x > 0.0 && y > 0.0 {
                (x.ln() + f * (y.ln() - x.ln())).exp()
            } else {
                lerp(x, y)
            }
        };
        Sample {
            t,
            kw: a.kw,
            mass: lerp(a.mass, b.mass),
            core_mass: lerp(a.core_mass, b.core_mass),
            radius: lerpl(a.radius, b.radius),
            luminosity: lerpl(a.luminosity, b.luminosity),
            teff: lerpl(a.teff, b.teff),
            core_radius: lerpl(a.core_radius, b.core_radius),
            envelope_mass: lerp(a.envelope_mass, b.envelope_mass),
            envelope_depth: lerp(a.envelope_depth, b.envelope_depth),
            mdot: lerpl(a.mdot, b.mdot),
        }
    }

    /// Thin the track to at most `n` samples, always keeping every phase boundary.
    pub fn resample(&self, n: usize) -> Track {
        if self.samples.len() <= n || n < 4 {
            return self.clone();
        }
        let mut keep = vec![false; self.samples.len()];
        keep[0] = true;
        *keep.last_mut().unwrap() = true;
        for e in &self.events {
            keep[e.index] = true;
            if e.index > 0 {
                keep[e.index - 1] = true;
            }
        }
        let stride = self.samples.len() as f64 / n as f64;
        let mut x = 0.0;
        while (x as usize) < self.samples.len() {
            keep[x as usize] = true;
            x += stride;
        }
        let mut samples = Vec::new();
        let mut map = vec![0usize; self.samples.len()];
        for (i, s) in self.samples.iter().enumerate() {
            if keep[i] {
                samples.push(s.clone());
            }
            map[i] = samples.len().saturating_sub(1);
        }
        let events = self.events.iter().map(|e| Event { index: map[e.index], ..e.clone() }).collect();
        Track { initial_mass: self.initial_mass, z: self.z, samples, events }
    }
}

/// Zero-age main-sequence properties of a star.
#[derive(Clone, Debug, Serialize)]
pub struct Zams {
    pub mass: f64,
    pub z: f64,
    pub luminosity: f64,
    pub radius: f64,
    pub teff: f64,
    pub spectral_type: String,
    /// Main-sequence lifetime (Myr).
    pub t_ms: f64,
    /// Time of the base of the giant branch (Myr).
    pub t_bgb: f64,
}

pub fn zams(mass: f64, z: f64) -> Zams {
    let met = Metallicity::new(z);
    let m = mass.clamp(0.08, 150.0);
    let s = StarState::new(&met, m);
    let teff = s.teff();
    Zams {
        mass: m,
        z: met.z,
        luminosity: s.lum,
        radius: s.r,
        teff,
        spectral_type: spectral_type(teff),
        t_ms: s.t.tm,
        t_bgb: s.t.tscls[1],
    }
}
