//! Stellar-wind mass loss (`mlwind` of SSE) and adaptive time steps (`deltat`).

use super::star::StarTimes;

/// Mass-loss rate in M☉ / yr.
///
/// Combines Nieuwenhuijzen & de Jager (1990) for luminous stars, Reimers (1975)
/// on the giant branches, Vassiliadis & Wood (1993) on the AGB,
/// Hamann & Koesterke (1998) for Wolf-Rayet-like stars and an LBV-like term
/// beyond the Humphreys-Davidson limit, as in Hurley, Pols & Tout (2000).
pub fn mlwind(kw: i32, lum: f64, r: f64, mt: f64, mc: f64, z: f64, neta: f64) -> f64 {
    if mt <= 0.0 || kw >= 10 {
        return 0.0;
    }
    let mut dms = 0.0;
    if lum > 4000.0 {
        let x = 1.0f64.min((lum - 4000.0) / 500.0);
        dms = 9.6e-15 * x * r.powf(0.81) * lum.powf(1.24) * mt.powf(0.16);
        dms *= (z / 0.02).sqrt();
    }
    if (2..=9).contains(&kw) {
        let mut dml = neta * 4.0e-13 * r * lum / mt;
        if kw == 5 || kw == 6 {
            let p0 = 10f64.powf(-2.07 - 0.9 * mt.log10() + 1.94 * r.log10()).min(2000.0);
            let mut dmt = 10f64.powf(-11.4 + 0.0125 * (p0 - 100.0 * (mt - 2.5).max(0.0)));
            dmt = dmt.min(1.36e-9 * lum);
            dml = dml.max(dmt);
        }
        dms = dms.max(dml);
        if kw > 6 {
            dms = dms.max(1.0e-13 * lum.powf(1.5));
        } else {
            let mew = ((mt - mc) / mt) * 5.0f64.min(1.2f64.max((lum / 7.0e4).powf(-0.5)));
            if mew < 1.0 {
                dms = dms.max(1.0e-13 * lum.powf(1.5) * (1.0 - mew));
            }
            let x = 1.0e-5 * r * lum.sqrt();
            if lum > 6.0e5 && x > 1.0 {
                dms += 0.1 * (x - 1.0).powi(3) * (lum / 6.0e5 - 1.0);
            }
        }
    }
    dms
}

/// Fractions of a phase covered per step on the MS/HG, GB/CHeB and AGB.
pub const PTS1: f64 = 0.006;
pub const PTS2: f64 = 0.01;
pub const PTS3: f64 = 0.02;

/// Returns `(dt, dtr)`: the suggested step and the time to the next phase boundary (Myr).
pub fn deltat(kw: i32, age: f64, t: &StarTimes, prev_dt: f64) -> (f64, f64) {
    let ts = &t.tscls;
    let (tm, tn) = (t.tm, t.tn);
    match kw {
        0 | 1 => (PTS1 * tm, tm - age),
        2 => (PTS1 * (ts[1] - tm), ts[1] - age),
        3 => {
            let dt = if age < ts[6] { PTS2 * (ts[4] - age) } else { PTS2 * (ts[5] - age) };
            (dt, ts[2].min(tn) - age)
        }
        4 => (PTS2 * ts[3], tn.min(ts[2] + ts[3]) - age),
        5 => {
            let dt = if age < ts[9] { PTS3 * (ts[7] - age) } else { PTS3 * (ts[8] - age) };
            (dt, tn.min(ts[13]) - age)
        }
        6 => {
            let dt = if age < ts[12] { PTS3 * (ts[10] - age) } else { PTS3 * (ts[11] - age) };
            (dt.min(0.005), tn - age)
        }
        7 => (PTS1 * tm, tm - age),
        8 | 9 => {
            let dt = if age < ts[6] { PTS2 * (ts[4] - age) } else { PTS2 * (ts[5] - age) };
            (dt, tn - age)
        }
        _ => {
            let dt = (prev_dt * 10.0).max(0.1).min(500.0);
            (dt, dt)
        }
    }
}
