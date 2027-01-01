//! Characteristic luminosities and timescales of a star (`star` of SSE).

use super::funcs as f;
use super::zcnsts::Metallicity;

/// Chandrasekhar mass used by SSE.
pub const MCH: f64 = 1.44;

/// Timescales (Myr), characteristic luminosities (L☉) and giant-branch
/// parameters of a star with a given effective initial mass.
#[derive(Clone, Debug)]
pub struct StarTimes {
    /// Main-sequence lifetime.
    pub tm: f64,
    /// Nuclear-burning lifetime with the current core and envelope.
    pub tn: f64,
    /// tscls(1..=14) of Hurley et al. (2000).
    pub tscls: [f64; 21],
    /// lums(1..=8).
    pub lums: [f64; 11],
    /// GB(1..=10) giant-branch parameters.
    pub gb: [f64; 11],
}

impl Default for StarTimes {
    fn default() -> Self {
        StarTimes { tm: 0.0, tn: 0.0, tscls: [0.0; 21], lums: [0.0; 11], gb: [0.0; 11] }
    }
}

/// Fill `t` for stellar type `kw`, effective initial mass `mass` and current mass `mt`.
pub fn star(z: &Metallicity, kw: i32, mass: f64, mt: f64, t: &mut StarTimes) {
    let zp = &z.zpars;
    if (7..=9).contains(&kw) {
        helium_star(mass, mt, t);
        return;
    }
    if kw >= 10 {
        t.tm = 1.0e10;
        t.tscls[1] = t.tm;
        t.tn = 1.0e10;
        return;
    }
    let ts = &mut t.tscls;
    let lums = &mut t.lums;
    let gb = &mut t.gb;

    ts[1] = f::tbgbf(z, mass);
    t.tm = zp[8].max(f::thookf(z, mass)) * ts[1];
    lums[1] = f::lzamsf(z, mass);
    lums[2] = f::ltmsf(z, mass);

    gb[1] = 10f64.powf((-4.8f64).max((-5.7 + 0.8 * mass).min(-4.1 + 0.14 * mass)));
    gb[2] = 1.27e-5;
    gb[8] = 8.0e-5;
    gb[3] = 3.0e4f64.max(500.0 + 1.75e4 * mass.powf(0.6));
    if mass <= 2.0 {
        gb[4] = zp[6];
        gb[5] = 6.0;
        gb[6] = 3.0;
    } else if mass < 2.5 {
        let dx = zp[6] - (0.975 * zp[6] - 0.18 * 2.5);
        gb[4] = zp[6] - dx * (mass - 2.0) / 0.5;
        gb[5] = 6.0 - (mass - 2.0) / 0.5;
        gb[6] = 3.0 - (mass - 2.0) / 0.5;
    } else {
        gb[4] = (-1.0f64).max(0.5 * zp[6] - 0.06 * mass);
        gb[4] = gb[4].max(0.975 * zp[6] - 0.18 * mass);
        gb[5] = 5.0;
        gb[6] = 2.0;
    }
    gb[4] = 10f64.powf(gb[4]);
    gb[7] = (gb[3] / gb[4]).powf(1.0 / (gb[5] - gb[6]));
    lums[6] = gb[4] * gb[7].powf(gb[5]);

    lums[4] = f::lheif(z, mass, zp[2]);
    lums[7] = f::lbagbf(z, mass, zp[2]);

    if mass < 0.1 && kw <= 1 {
        ts[2] = 1.1 * ts[1];
        ts[3] = 0.1 * ts[1];
        lums[3] = f::lbgbf(z, mass);
        t.tn = 1.0e10;
        return;
    }

    let gb = *gb;
    let tgb;
    if mass <= zp[3] {
        lums[3] = f::lbgbf(z, mass);
        ts[4] = ts[1] + (1.0 / ((gb[5] - 1.0) * gb[1] * gb[4])) * (gb[4] / lums[3]).powf((gb[5] - 1.0) / gb[5]);
        ts[6] = ts[4] - (ts[4] - ts[1]) * (lums[3] / lums[6]).powf((gb[5] - 1.0) / gb[5]);
        ts[5] = ts[6] + (1.0 / ((gb[6] - 1.0) * gb[1] * gb[3])) * (gb[3] / lums[6]).powf((gb[6] - 1.0) / gb[6]);
        if lums[4] <= lums[6] {
            ts[2] = ts[4] - (1.0 / ((gb[5] - 1.0) * gb[1] * gb[4])) * (gb[4] / lums[4]).powf((gb[5] - 1.0) / gb[5]);
        } else {
            ts[2] = ts[5] - (1.0 / ((gb[6] - 1.0) * gb[1] * gb[3])) * (gb[3] / lums[4]).powf((gb[6] - 1.0) / gb[6]);
        }
        tgb = ts[2] - ts[1];
        if mass <= zp[2] {
            let mc1 = f::mcgbf(lums[4], &gb, lums[6]);
            lums[5] = f::lzahbf(z, mass, mc1, zp[2]);
            ts[3] = f::thef(z, mass, mc1, zp[2]);
        } else {
            lums[5] = f::lhef(z, mass) * lums[4];
            ts[3] = f::thef(z, mass, 1.0, zp[2]) * ts[1];
        }
    } else {
        ts[2] = ts[1];
        ts[3] = f::thef(z, mass, 1.0, zp[2]) * ts[1];
        lums[5] = lums[7];
        lums[3] = lums[4];
        tgb = 0.0;
    }
    let mut gbw = gb;
    gbw[9] = if mass <= zp[2] {
        f::mcgbf(lums[3], &gb, lums[6])
    } else if mass <= zp[3] {
        f::mcheif(z, mass, zp[2], zp[9])
    } else {
        f::mcheif(z, mass, zp[2], zp[10])
    };
    t.gb = gbw;
    let gb = gbw;

    let tbagb = ts[2] + ts[3];
    ts[7] = tbagb + (1.0 / ((gb[5] - 1.0) * gb[8] * gb[4])) * (gb[4] / lums[7]).powf((gb[5] - 1.0) / gb[5]);
    ts[9] = ts[7] - (ts[7] - tbagb) * (lums[7] / lums[6]).powf((gb[5] - 1.0) / gb[5]);
    ts[8] = ts[9] + (1.0 / ((gb[6] - 1.0) * gb[8] * gb[3])) * (gb[3] / lums[6]).powf((gb[6] - 1.0) / gb[6]);

    let mcbagb = f::mcagbf(z, mass);
    let mut mc1 = mcbagb;
    if (0.8..2.25).contains(&mc1) {
        mc1 = 0.44 * mc1 + 0.448;
    }
    lums[8] = f::lmcgbf(mc1, &gb);
    if mc1 <= gb[7] {
        ts[13] = ts[7] - (1.0 / ((gb[5] - 1.0) * gb[8] * gb[4])) * mc1.powf(1.0 - gb[5]);
    } else {
        ts[13] = ts[8] - (1.0 / ((gb[6] - 1.0) * gb[8] * gb[3])) * mc1.powf(1.0 - gb[6]);
    }
    if mc1 <= gb[7] {
        ts[10] = ts[13] + (1.0 / ((gb[5] - 1.0) * gb[2] * gb[4])) * (gb[4] / lums[8]).powf((gb[5] - 1.0) / gb[5]);
        ts[12] = ts[10] - (ts[10] - ts[13]) * (lums[8] / lums[6]).powf((gb[5] - 1.0) / gb[5]);
        ts[11] = ts[12] + (1.0 / ((gb[6] - 1.0) * gb[2] * gb[3])) * (gb[3] / lums[6]).powf((gb[6] - 1.0) / gb[6]);
    } else {
        ts[10] = ts[7];
        ts[12] = ts[9];
        ts[11] = ts[13] + (1.0 / ((gb[6] - 1.0) * gb[2] * gb[3])) * (gb[3] / lums[8]).powf((gb[6] - 1.0) / gb[6]);
    }

    let tau = ts[2] + ts[3];
    let mc2 = f::mcgbtf(tau, gb[8], &gb, ts[7], ts[8], ts[9]);
    let mut mcmax = MCH.max(0.773 * mcbagb - 0.35).max(1.05 * mc2);
    if mcmax <= mc1 {
        if mcmax <= gb[7] {
            ts[14] = ts[7] - (1.0 / ((gb[5] - 1.0) * gb[8] * gb[4])) * mcmax.powf(1.0 - gb[5]);
        } else {
            ts[14] = ts[8] - (1.0 / ((gb[6] - 1.0) * gb[8] * gb[3])) * mcmax.powf(1.0 - gb[6]);
        }
    } else {
        let lambda = 0.9f64.min(0.3 + 0.001 * mass.powi(5));
        mcmax = (mcmax - lambda * mc1) / (1.0 - lambda);
        if mcmax <= gb[7] {
            ts[14] = ts[10] - (1.0 / ((gb[5] - 1.0) * gb[2] * gb[4])) * mcmax.powf(1.0 - gb[5]);
        } else {
            ts[14] = ts[11] - (1.0 / ((gb[6] - 1.0) * gb[2] * gb[3])) * mcmax.powf(1.0 - gb[6]);
        }
    }
    ts[14] = tbagb.max(ts[14]);

    // Nuclear timescale with the present (core) mass.
    let tn;
    if (mt - mcbagb).abs() < 1.0e-14 && kw < 5 {
        tn = tbagb;
    } else if mt > mcbagb || (mt >= mc1 && kw > 4) {
        let m = if kw == 6 {
            let lambda = 0.9f64.min(0.3 + 0.001 * mass.powi(5));
            (mt - lambda * mc1) / (1.0 - lambda)
        } else {
            mt
        };
        tn = if m <= gb[7] {
            ts[10] - (1.0 / ((gb[5] - 1.0) * gb[2] * gb[4])) * m.powf(1.0 - gb[5])
        } else {
            ts[11] - (1.0 / ((gb[6] - 1.0) * gb[2] * gb[3])) * m.powf(1.0 - gb[6])
        };
    } else if mass > zp[3] {
        let mc1 = f::mcheif(z, mass, zp[2], zp[10]);
        tn = if mt <= mc1 { ts[2] } else { ts[2] + ts[3] * ((mt - mc1) / (mcbagb - mc1)) };
    } else if mass <= zp[2] {
        let mc1 = f::mcgbf(lums[3], &gb, lums[6]);
        let mc2 = f::mcgbf(lums[4], &gb, lums[6]);
        tn = if mt <= mc1 {
            ts[1]
        } else if mt <= mc2 {
            if mt <= gb[7] {
                ts[4] - (1.0 / ((gb[5] - 1.0) * gb[1] * gb[4])) * mt.powf(1.0 - gb[5])
            } else {
                ts[5] - (1.0 / ((gb[6] - 1.0) * gb[1] * gb[3])) * mt.powf(1.0 - gb[6])
            }
        } else {
            ts[2] + ts[3] * ((mt - mc2) / (mcbagb - mc2))
        };
    } else {
        let mc1 = f::mcheif(z, mass, zp[2], zp[9]);
        let mc2 = f::mcheif(z, mass, zp[2], zp[10]);
        tn = if mt <= mc1 {
            ts[1]
        } else if mt <= mc2 {
            ts[1] + tgb * ((mt - mc1) / (mc2 - mc1))
        } else {
            ts[2] + ts[3] * ((mt - mc2) / (mcbagb - mc2))
        };
    }
    t.tn = tn.min(ts[14]);
}

fn helium_star(mass: f64, mt: f64, t: &mut StarTimes) {
    let tm = f::themsf(mass);
    t.tm = tm;
    t.tscls[1] = tm;
    t.lums[1] = f::lzhef(mass);
    let am = 0.0f64.max(0.85 - 0.08 * mass);
    t.lums[2] = t.lums[1] * (1.0 + 0.45 + am);
    let gb = &mut t.gb;
    gb[8] = 8.0e-5;
    gb[3] = 4.1e4;
    gb[4] = 5.5e4 / (1.0 + 0.4 * mass.powi(4));
    gb[5] = 5.0;
    gb[6] = 3.0;
    gb[7] = (gb[3] / gb[4]).powf(1.0 / (gb[5] - gb[6]));
    t.lums[6] = gb[4] * gb[7].powf(gb[5]);
    let gb = t.gb;
    let mc1 = f::mcgbf(t.lums[2], &gb, t.lums[6]);
    let ts = &mut t.tscls;
    ts[4] = tm + (1.0 / ((gb[5] - 1.0) * gb[8] * gb[4])) * mc1.powf(1.0 - gb[5]);
    ts[6] = ts[4] - (ts[4] - tm) * (gb[7] / mc1).powf(1.0 - gb[5]);
    ts[5] = ts[6] + (1.0 / ((gb[6] - 1.0) * gb[8] * gb[3])) * gb[7].powf(1.0 - gb[6]);
    let mut mtc = mt.min(1.45 * mt - 0.31);
    if mtc <= 0.0 {
        mtc = mt;
    }
    let mcmax = mtc.min(MCH.max(0.773 * mass - 0.35));
    ts[14] = if mcmax <= gb[7] {
        ts[4] - (1.0 / ((gb[5] - 1.0) * gb[8] * gb[4])) * mcmax.powf(1.0 - gb[5])
    } else {
        ts[5] - (1.0 / ((gb[6] - 1.0) * gb[8] * gb[3])) * mcmax.powf(1.0 - gb[6])
    };
    ts[14] = ts[14].max(tm);
    t.tn = ts[14];
}
