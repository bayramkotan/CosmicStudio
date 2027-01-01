//! Analytic fitting formulae (`zfuncs` of SSE) — Hurley, Pols & Tout (2000).
//! Masses in M☉, luminosities in L☉, radii in R☉, times in Myr.

use super::zcnsts::Metallicity;

// ---------------------------------------------------------------- main sequence

pub fn lzamsf(z: &Metallicity, m: f64) -> f64 {
    let a = &z.msp;
    let mx = m.sqrt();
    (a[1] * m.powi(5) * mx + a[2] * m.powi(11))
        / (a[3] + m.powi(3) + a[4] * m.powi(5) + a[5] * m.powi(7) + a[6] * m.powi(8) + a[7] * m.powi(9) * mx)
}

pub fn rzamsf(z: &Metallicity, m: f64) -> f64 {
    let a = &z.msp;
    let mx = m.sqrt();
    ((a[8] * m.powi(2) + a[9] * m.powi(6)) * mx + a[10] * m.powi(11) + (a[11] + a[12] * mx) * m.powi(19))
        / (a[13] + a[14] * m.powi(2) + (a[15] * m.powi(8) + m.powi(18) + a[16] * m.powi(19)) * mx)
}

pub fn tbgbf(z: &Metallicity, m: f64) -> f64 {
    let a = &z.msp;
    (a[17] + a[18] * m.powi(4) + a[19] * m.powf(5.5) + m.powi(7)) / (a[20] * m.powi(2) + a[21] * m.powi(7))
}

pub fn thookf(z: &Metallicity, m: f64) -> f64 {
    let a = &z.msp;
    let t = 1.0 - 0.01 * (a[22] / m.powf(a[23])).max(a[24] + a[25] / m.powf(a[26]));
    t.max(0.5)
}

pub fn ltmsf(z: &Metallicity, m: f64) -> f64 {
    let a = &z.msp;
    (a[27] * m.powi(3) + a[28] * m.powi(4) + a[29] * m.powf(a[32] + 1.8)) / (a[30] + a[31] * m.powi(5) + m.powf(a[32]))
}

pub fn lalphf(z: &Metallicity, m: f64) -> f64 {
    let a = &z.msp;
    let mcut = 2.0;
    if m >= mcut {
        (a[33] + a[34] * m.powf(a[36])) / (m.powf(0.4) + a[35] * m.powf(1.9))
    } else if m <= 0.5 {
        a[39]
    } else if m <= 0.7 {
        a[39] + ((0.3 - a[39]) / 0.2) * (m - 0.5)
    } else if m <= a[37] {
        0.3 + ((a[40] - 0.3) / (a[37] - 0.7)) * (m - 0.7)
    } else if m <= a[38] {
        a[40] + ((a[41] - a[40]) / (a[38] - a[37])) * (m - a[37])
    } else {
        a[41] + ((a[42] - a[41]) / (mcut - a[38])) * (m - a[38])
    }
}

pub fn lbetaf(z: &Metallicity, m: f64) -> f64 {
    let a = &z.msp;
    let mut b = (a[43] - a[44] * m.powf(a[45])).max(0.0);
    if m > a[46] && b > 0.0 {
        let a1 = a[43] - a[44] * a[46].powf(a[45]);
        b = (a1 - 10.0 * a1 * (m - a[46])).max(0.0);
    }
    b
}

pub fn lnetaf(z: &Metallicity, m: f64) -> f64 {
    let v = if m <= 1.0 {
        10.0
    } else if m >= 1.1 {
        20.0
    } else {
        10.0 + 100.0 * (m - 1.0)
    };
    v.min(z.msp[97])
}

pub fn lhookf(z: &Metallicity, m: f64, mhook: f64) -> f64 {
    let a = &z.msp;
    if m <= mhook {
        0.0
    } else if m >= a[51] {
        (a[47] / m.powf(a[48])).min(a[49] / m.powf(a[50]))
    } else {
        let a2 = (a[47] / a[51].powf(a[48])).min(a[49] / a[51].powf(a[50]));
        a2 * ((m - mhook) / (a[51] - mhook)).powf(0.4)
    }
}

pub fn rtmsf(z: &Metallicity, m: f64) -> f64 {
    let a = &z.msp;
    let m2 = a[62] + 0.1;
    if m <= a[62] {
        let rchk = 1.5 * rzamsf(z, m);
        rchk.max((a[52] + a[53] * m.powf(a[55])) / (a[54] + m.powf(a[56])))
    } else if m >= m2 {
        (a[57] * m.powi(3) + a[58] * m.powf(a[61]) + a[59] * m.powf(a[61] + 1.5)) / (a[60] + m.powi(5))
    } else {
        a[63] + ((a[64] - a[63]) / 0.1) * (m - a[62])
    }
}

pub fn ralphf(z: &Metallicity, m: f64) -> f64 {
    let a = &z.msp;
    if m <= 0.5 {
        a[73]
    } else if m <= 0.65 {
        a[73] + ((a[74] - a[73]) / 0.15) * (m - 0.5)
    } else if m <= a[70] {
        a[74] + ((a[75] - a[74]) / (a[70] - 0.65)) * (m - 0.65)
    } else if m <= a[71] {
        a[75] + ((a[76] - a[75]) / (a[71] - a[70])) * (m - a[70])
    } else if m <= a[72] {
        (a[65] * m.powf(a[67])) / (a[66] + m.powf(a[68]))
    } else {
        let a5 = (a[65] * a[72].powf(a[67])) / (a[66] + a[72].powf(a[68]));
        a5 + a[69] * (m - a[72])
    }
}

pub fn rbetaf(z: &Metallicity, m: f64) -> f64 {
    let a = &z.msp;
    let (m2, m3) = (2.0f64, 16.0f64);
    let b = if m <= 1.0 {
        1.06
    } else if m <= a[82] {
        1.06 + ((a[81] - 1.06) / (a[82] - 1.0)) * (m - 1.0)
    } else if m <= m2 {
        let b2 = (a[77] * m2.powf(3.5)) / (a[78] + m2.powf(a[79]));
        a[81] + ((b2 - a[81]) / (m2 - a[82])) * (m - a[82])
    } else if m <= m3 {
        (a[77] * m.powf(3.5)) / (a[78] + m.powf(a[79]))
    } else {
        let b3 = (a[77] * m3.powf(3.5)) / (a[78] + m3.powf(a[79]));
        b3 + a[80] * (m - m3)
    };
    b - 1.0
}

pub fn rgammf(z: &Metallicity, m: f64) -> f64 {
    let a = &z.msp;
    let m1 = 1.0f64;
    if m > a[88] + 0.1 {
        return 0.0;
    }
    let mut b1 = 0.0f64.max(a[83] + a[84] * (m1 - a[85]).powf(a[86]));
    let g = if m <= m1 {
        a[83] + a[84] * (m - a[85]).abs().powf(a[86])
    } else if m <= a[88] {
        b1 + (a[89] - b1) * ((m - m1) / (a[88] - m1)).powf(a[87])
    } else {
        if a[88] > m1 {
            b1 = a[89];
        }
        b1 - 10.0 * b1 * (m - a[88])
    };
    g.max(0.0)
}

pub fn rhookf(z: &Metallicity, m: f64, mhook: f64) -> f64 {
    let a = &z.msp;
    if m <= mhook {
        0.0
    } else if m <= a[94] {
        a[95] * ((m - mhook) / (a[94] - mhook)).sqrt()
    } else if m <= 2.0 {
        let m2 = 2.0f64;
        let b2 = (a[90] + a[91] * m2.powf(3.5)) / (a[92] * m2.powi(3) + m2.powf(a[93])) - 1.0;
        a[95] + (b2 - a[95]) * ((m - a[94]) / (m2 - a[94])).powf(a[96])
    } else {
        (a[90] + a[91] * m.powf(3.5)) / (a[92] * m.powi(3) + m.powf(a[93])) - 1.0
    }
}

// ---------------------------------------------------------------- giant branches

pub fn lbgbf(z: &Metallicity, m: f64) -> f64 {
    let a = &z.gbp;
    (a[1] * m.powf(a[5]) + a[2] * m.powf(a[8])) / (a[3] + a[4] * m.powf(a[7]) + m.powf(a[6]))
}

pub fn lbagbf(z: &Metallicity, m: f64, mhefl: f64) -> f64 {
    let a = &z.gbp;
    if m < mhefl {
        let a4 = (a[9] * mhefl.powf(a[10]) - a[16]) / ((mhefl * a[11]).exp() * a[16]);
        a[9] * m.powf(a[10]) / (1.0 + a4 * (m * a[11]).exp())
    } else {
        (a[12] + a[13] * m.powf(a[15] + 1.8)) / (a[14] + m.powf(a[15]))
    }
}

pub fn rgbf(z: &Metallicity, m: f64, lum: f64) -> f64 {
    let a = &z.gbp;
    let a1 = (a[20] / m.powf(a[21])).min(a[22] / m.powf(a[23]));
    a1 * (lum.powf(a[18]) + a[17] * lum.powf(a[19]))
}

pub fn ragbf(z: &Metallicity, m: f64, lum: f64, mhelf: f64) -> f64 {
    let a = &z.gbp;
    let m1 = mhelf - 0.2;
    let xx = if m >= mhelf {
        a[24]
    } else if m >= m1 {
        1.0 + 5.0 * (a[24] - 1.0) * (m - m1)
    } else {
        1.0
    };
    let a4 = xx * a[19];
    let a1 = if m <= m1 {
        a[29] + a[30] * m
    } else if m >= mhelf {
        (a[25] / m.powf(a[26])).min(a[27] / m.powf(a[28]))
    } else {
        a[31] + 5.0 * (a[32] - a[31]) * (m - m1)
    };
    a1 * (lum.powf(a[18]) + a[17] * lum.powf(a4))
}

pub fn mctmsf(m: f64) -> f64 {
    let m525 = m.powf(21.0 / 4.0);
    (1.586 + m525) / (2.434 + 1.02 * m525)
}

pub fn mcagbf(z: &Metallicity, m: f64) -> f64 {
    let a = &z.gbp;
    (a[37] + a[35] * m.powf(a[36])).powf(0.25)
}

pub fn mcheif(z: &Metallicity, m: f64, mhefl: f64, mchefl: f64) -> f64 {
    let a = &z.gbp;
    let mcbagb = mcagbf(z, m);
    let a3 = mchefl.powi(4) - a[33] * mhefl.powf(a[34]);
    (0.95 * mcbagb).min((a3 + a[33] * m.powf(a[34])).powf(0.25))
}

/// Core mass on the GB / AGB as a function of time (core-mass–luminosity relation).
pub fn mcgbtf(t: f64, aa: f64, gb: &[f64; 11], tinf1: f64, tinf2: f64, tx: f64) -> f64 {
    if t <= tx {
        ((gb[5] - 1.0) * aa * gb[4] * (tinf1 - t)).powf(1.0 / (1.0 - gb[5]))
    } else {
        ((gb[6] - 1.0) * aa * gb[3] * (tinf2 - t)).powf(1.0 / (1.0 - gb[6]))
    }
}

pub fn lgbtf(t: f64, aa: f64, gb: &[f64; 11], tinf1: f64, tinf2: f64, tx: f64) -> f64 {
    if t <= tx {
        gb[4] * ((gb[5] - 1.0) * aa * gb[4] * (tinf1 - t)).powf(gb[5] / (1.0 - gb[5]))
    } else {
        gb[3] * ((gb[6] - 1.0) * aa * gb[3] * (tinf2 - t)).powf(gb[6] / (1.0 - gb[6]))
    }
}

pub fn mcgbf(lum: f64, gb: &[f64; 11], lx: f64) -> f64 {
    if lum <= lx {
        (lum / gb[4]).powf(1.0 / gb[5])
    } else {
        (lum / gb[3]).powf(1.0 / gb[6])
    }
}

pub fn lmcgbf(mc: f64, gb: &[f64; 11]) -> f64 {
    if mc <= gb[7] {
        gb[4] * mc.powf(gb[5])
    } else {
        gb[3] * mc.powf(gb[6])
    }
}

pub fn lheif(z: &Metallicity, m: f64, mhefl: f64) -> f64 {
    let a = &z.gbp;
    if m < mhefl {
        a[38] * m.powf(a[39]) / (1.0 + a[41] * (m * a[40]).exp())
    } else {
        (a[42] + a[43] * m.powf(3.8)) / (a[44] + m * m)
    }
}

pub fn lhef(z: &Metallicity, m: f64) -> f64 {
    let a = &z.gbp;
    (a[45] + a[46] * m.powf(a[48] + 0.1)) / (a[47] + m.powf(a[48]))
}

pub fn rminf(z: &Metallicity, m: f64) -> f64 {
    let a = &z.gbp;
    let mx = m.powf(a[53]);
    (a[49] * m + (a[50] * m).powf(a[52]) * mx) / (a[51] + mx)
}

pub fn thef(z: &Metallicity, m: f64, mc: f64, mhefl: f64) -> f64 {
    let a = &z.gbp;
    if m <= mhefl {
        let mm = ((mhefl - m) / (mhefl - mc)).max(1.0e-12);
        (a[54] + (themsf(mc) - a[54]) * mm.powf(a[55])) * (1.0 + a[57] * (m * a[56]).exp())
    } else {
        let mm = m.powi(5);
        (a[58] * m.powf(a[61]) + a[59] * mm) / (a[60] + mm)
    }
}

pub fn tblf(z: &Metallicity, m: f64, mhefl: f64, mfgb: f64) -> f64 {
    let a = &z.gbp;
    let mr = mhefl / mfgb;
    let t = if m <= mfgb {
        let m1 = m / mfgb;
        let m2 = (m1.log10() / mr.log10()).max(1.0e-12);
        a[64] * m1.powf(a[63]) + a[65] * m2.powf(a[62])
    } else {
        let r1 = (1.0 - rminf(z, m) / ragbf(z, m, lheif(z, m, mhefl), mhefl)).max(1.0e-12);
        a[66] * m.powf(a[67]) * r1.powf(a[68])
    };
    let t = t.clamp(0.0, 1.0);
    if t < 1.0e-10 {
        0.0
    } else {
        t
    }
}

pub fn lzahbf(z: &Metallicity, m: f64, mc: f64, mhefl: f64) -> f64 {
    let a = &z.gbp;
    let a5 = lzhef(mc);
    let a4 = (a[69] + a5 - a[74]) / ((a[74] - a5) * (a[71] * mhefl).exp());
    let mm = ((m - mc) / (mhefl - mc)).max(1.0e-12);
    a5 + (1.0 + a[72]) * a[69] * mm.powf(a[70]) / ((1.0 + a[72] * mm.powf(a[73])) * (1.0 + a4 * (m * a[71]).exp()))
}

pub fn rzahbf(z: &Metallicity, m: f64, mc: f64, mhefl: f64) -> f64 {
    let a = &z.gbp;
    let rx = rzhef(mc);
    let ry = rgbf(z, m, lzahbf(z, m, mc, mhefl));
    let mm = ((m - mc) / (mhefl - mc)).max(1.0e-12);
    let f = (1.0 + a[76]) * mm.powf(a[75]) / (1.0 + a[76] * mm.powf(a[77]));
    (1.0 - f) * rx + f * ry
}

// ---------------------------------------------------------------- naked helium stars

pub fn lzhef(m: f64) -> f64 {
    let m15 = m * m.sqrt();
    1.5262e4 * m.powf(41.0 / 4.0) / (0.0469 + m.powi(6) * (31.18 + m15 * (29.54 + m15)))
}

pub fn rzhef(m: f64) -> f64 {
    0.2391 * m.powf(4.6) / (0.0065 + (0.162 + m) * m.powi(3))
}

pub fn themsf(m: f64) -> f64 {
    (0.4129 + 18.81 * m.powi(4) + 1.853 * m.powi(6)) / m.powf(6.5)
}

pub fn rhehgf(m: f64, lum: f64, rx: f64, lx: f64) -> f64 {
    let cm = 2.0e-3 * m.powf(2.5) / (2.0 + m.powi(5));
    rx * (lum / lx).powf(0.2) + 0.02 * ((cm * lum).exp() - (cm * lx).exp())
}

pub fn rhegbf(lum: f64) -> f64 {
    0.08 * lum.powf(0.75)
}

// ---------------------------------------------------------------- small-envelope perturbations

pub fn lpertf(m: f64, mew: f64) -> f64 {
    let b = 0.002 * 1.0f64.max(2.5 / m);
    let c = 3.0;
    ((1.0 + b.powf(c)) * (mew / b).powf(c)) / (1.0 + (mew / b).powf(c))
}

pub fn rpertf(m: f64, mew: f64, r: f64, rc: f64) -> f64 {
    if mew <= 0.0 {
        return 0.0;
    }
    let a = 0.1;
    let b = 0.006 * 1.0f64.max(2.5 / m);
    let c = 3.0;
    let q = (r / rc).ln();
    let fac = (a / q).min(-14.0 / mew.log10());
    ((1.0 + b.powf(c)) * (mew / b).powf(c) * mew.powf(fac)) / (1.0 + (mew / b).powf(c))
}
