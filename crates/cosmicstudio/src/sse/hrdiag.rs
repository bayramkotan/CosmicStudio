//! Position of a star in the H-R diagram at a given age (`hrdiag` of SSE),
//! including core mass, core radius, convective envelope and the remnant
//! assignment at the end of nuclear burning.

use super::funcs as f;
use super::star::{star, StarTimes, MCH};
use super::zcnsts::Metallicity;

const MLP: f64 = 12.0;
const TINY: f64 = 1.0e-14;
const TAUMIN: f64 = 5.0e-8;
const LUM0: f64 = 7.0e4;
const KAP: f64 = -0.5;
const AHE: f64 = 4.0;
const ACO: f64 = 16.0;
/// Maximum neutron-star mass (M☉); heavier compact remnants are black holes.
pub const MXNS: f64 = 3.0;

/// Full state of a single star as evolved by SSE.
#[derive(Clone, Debug)]
pub struct StarState {
    /// Hurley stellar type k (0 … 15).
    pub kw: i32,
    /// Effective initial mass (M☉) that sets the timescales.
    pub mass: f64,
    /// Current mass (M☉).
    pub mt: f64,
    /// Age within the current evolution sequence (Myr).
    pub aj: f64,
    /// Radius (R☉).
    pub r: f64,
    /// Luminosity (L☉).
    pub lum: f64,
    /// Core mass (M☉).
    pub mc: f64,
    /// Core radius (R☉).
    pub rc: f64,
    /// Mass of the convective envelope (M☉).
    pub menv: f64,
    /// Depth of the convective envelope (R☉).
    pub renv: f64,
    /// Radius of gyration k² of the envelope.
    pub k2: f64,
    /// Giant-branch radius at this luminosity (R☉), used for envelope fits.
    pub rg: f64,
    /// Characteristic timescales and luminosities.
    pub t: StarTimes,
}

impl StarState {
    pub fn new(z: &Metallicity, mass: f64) -> Self {
        let kw = if mass < 0.7 { 0 } else { 1 };
        let mut t = StarTimes::default();
        star(z, kw, mass, mass, &mut t);
        let mut s = StarState {
            kw,
            mass,
            mt: mass,
            aj: 0.0,
            r: 0.0,
            lum: 0.0,
            mc: 0.0,
            rc: 0.0,
            menv: 0.0,
            renv: 0.0,
            k2: 0.15,
            rg: 0.0,
            t,
        };
        hrdiag(z, &mut s);
        s
    }

    /// Effective temperature (K) from L and R (SSE convention, T☉ ≈ 5780 K).
    pub fn teff(&self) -> f64 {
        if self.r <= 0.0 || self.lum <= 0.0 {
            return 0.0;
        }
        1000.0 * (1130.0 * self.lum / (self.r * self.r)).powf(0.25)
    }
}

fn wd_radius(m: f64) -> f64 {
    0.0115 * 1.48204e-6f64.max((MCH / m).powf(2.0 / 3.0) - (m / MCH).powf(2.0 / 3.0)).sqrt()
}

/// End of nuclear burning: white dwarf, neutron star, black hole or no remnant.
/// Follows Hurley et al. (2000) with the Belczynski et al. (2002) NS/BH masses.
fn assign_remnant(s: &mut StarState, mcbagb: f64) {
    let mc = s.mc;
    if mc < MCH {
        s.mt = mc;
        s.kw = if mcbagb < 1.6 { 11 } else { 12 };
        s.mass = s.mt;
    } else if mcbagb < 1.6 {
        // Carbon deflagration: no remnant.
        s.kw = 15;
        s.aj = 0.0;
        s.mt = 0.0;
        s.lum = 1.0e-10;
        s.r = 1.0e-10;
    } else {
        let mfeni = if mc < 2.5 { 0.161767 * mc + 1.067055 } else { 0.314154 * mc + 0.686088 };
        if mc <= 5.0 {
            s.mt = mfeni;
        } else if mc < 7.6 {
            s.mt = mfeni + (mc - 5.0) * (s.mt - mfeni) / 2.6;
        }
        s.mc = s.mt;
        s.kw = if s.mt <= MXNS { 13 } else { 14 };
    }
}

fn remnant_hrdiag(z: &Metallicity, s: &mut StarState) {
    if (10..=12).contains(&s.kw) {
        s.mc = s.mt;
        if s.mc >= MCH {
            if s.kw == 12 {
                s.kw = 13;
                s.aj = 0.0;
                s.mt = 1.3;
            } else {
                s.kw = 15;
                s.aj = 0.0;
                s.mt = 0.0;
                s.lum = 1.0e-10;
                s.r = 1.0e-10;
            }
        } else {
            let xx = if s.kw == 10 { AHE } else { ACO };
            s.lum = 635.0 * s.mt * z.zpars[14] / (xx * (s.aj + 0.1)).powf(1.4);
            let mut r = wd_radius(s.mt).min(0.1);
            if s.mt < 0.0005 {
                r = 0.09;
            }
            if s.mt < 0.000005 {
                r = 0.009;
            }
            s.r = r;
        }
    }
    if s.kw == 13 {
        s.mc = s.mt;
        if s.mc > MXNS {
            s.kw = 14;
            s.aj = 0.0;
        } else {
            s.lum = 0.02 * s.mt.powf(0.67) / s.aj.max(0.1).powi(2);
            s.r = 1.4e-5;
        }
    }
    if s.kw == 14 {
        s.mc = s.mt;
        s.lum = 1.0e-10;
        s.r = 4.24e-6 * s.mt;
    }
    if s.kw == 15 {
        s.aj = 0.0;
        s.mt = 0.0;
        s.mc = 0.0;
        s.lum = 1.0e-10;
        s.r = 1.0e-10;
    }
}

/// Compute L, R, Mc, Rc, Menv, Renv for the current age `s.aj`.
/// May change the stellar type (and the effective mass / age) on a transition.
pub fn hrdiag(z: &Metallicity, s: &mut StarState) {
    let zp = &z.zpars;
    let mut rzams = 1.0;
    let mut rtms = 1.0;
    let mut rg = 0.0;
    let mut mtc = s.mt;
    let mut lx = 0.0;
    let mut rx = 0.0;
    let mut mcx = 0.0;
    let mut go_he = s.kw > 6;

    if !go_he {
        let tscls = s.t.tscls;
        let lums = s.t.lums;
        let gb = s.t.gb;
        let tm = s.t.tm;
        let mass = s.mass;
        let mt = s.mt;
        let aj = s.aj;
        let tbagb = tscls[2] + tscls[3];
        let thg = tscls[1] - tm;
        rzams = f::rzamsf(z, mass);
        rtms = f::rtmsf(z, mass);

        if aj < tscls[1] {
            rg = f::rgbf(z, mt, lums[3]);
            if aj < tm {
                // ------------------------------------------------ main sequence
                s.mc = 0.0;
                let tau = aj / tm;
                let thook = f::thookf(z, mass) * tscls[1];
                let zeta = 0.01;
                let tau1 = (aj / thook).min(1.0);
                let tau2 = ((aj - (1.0 - zeta) * thook) / (zeta * thook)).clamp(0.0, 1.0);
                let dell = f::lhookf(z, mass, zp[1]);
                let dtau = tau1 * tau1 - tau2 * tau2;
                let alpha = f::lalphf(z, mass);
                let beta = f::lbetaf(z, mass);
                let eta = f::lnetaf(z, mass);
                let lxx = (lums[2] / lums[1]).log10();
                let xx = if tau > TAUMIN {
                    alpha * tau + beta * tau.powf(eta) + (lxx - alpha - beta) * tau * tau - dell * dtau
                } else {
                    alpha * tau + (lxx - alpha) * tau * tau - dell * dtau
                };
                s.lum = lums[1] * 10f64.powf(xx);

                let delr = f::rhookf(z, mass, zp[1]);
                let dtau = tau1.powi(3) - tau2.powi(3);
                let alpha = f::ralphf(z, mass);
                let beta = f::rbetaf(z, mass);
                let gamma = f::rgammf(z, mass);
                let rxx = (rtms / rzams).log10();
                let xx = if tau > TAUMIN {
                    alpha * tau + beta * tau.powi(10) + gamma * tau.powi(40) + (rxx - alpha - beta - gamma) * tau.powi(3)
                        - delr * dtau
                } else {
                    alpha * tau + (rxx - alpha) * tau.powi(3) - delr * dtau
                };
                s.r = rzams * 10f64.powf(xx);
                if mass < zp[1] - 0.3 {
                    s.kw = 0;
                    let rdgen = 0.0258 * (1.0 + zp[11]).powf(5.0 / 3.0) * mass.powf(-1.0 / 3.0);
                    s.r = s.r.max(rdgen);
                } else {
                    s.kw = 1;
                }
            } else {
                // ------------------------------------------------ Hertzsprung gap
                let mcx0 = s.mc;
                let mut mc = if mass <= zp[2] {
                    f::mcgbf(lums[3], &gb, lums[6])
                } else if mass <= zp[3] {
                    f::mcheif(z, mass, zp[2], zp[9])
                } else {
                    f::mcheif(z, mass, zp[2], zp[10])
                };
                let eta = f::mctmsf(mass);
                let tau = (aj - tm) / thg;
                mc = ((1.0 - tau) * eta + tau) * mc;
                mc = mc.max(mcx0);
                s.mc = mc;
                if mc >= mt {
                    s.aj = 0.0;
                    if mass > zp[2] {
                        s.mc = 0.0;
                        s.mass = mt;
                        s.kw = 7;
                        star(z, 7, s.mass, s.mt, &mut s.t);
                        go_he = true;
                    } else {
                        s.mc = mt;
                        s.mass = mt;
                        s.kw = 10;
                    }
                } else {
                    s.lum = lums[2] * (lums[3] / lums[2]).powf(tau);
                    let rxh = if mass <= zp[3] {
                        rg
                    } else {
                        let rmin = f::rminf(z, mass);
                        let ry = f::ragbf(z, mt, lums[4], zp[2]);
                        let mut rxh = rmin.min(ry);
                        if mass <= MLP {
                            let texp = (mass / MLP).ln() / (zp[3] / MLP).ln();
                            rxh = rmin * (rg / rmin).powf(texp);
                        }
                        let tau2 = f::tblf(z, mass, zp[2], zp[3]);
                        if tau2 < TINY {
                            rxh = ry;
                        }
                        rxh
                    };
                    s.r = rtms * (rxh / rtms).powf(tau);
                    s.kw = 2;
                }
            }
        } else if aj < tscls[2] {
            // ---------------------------------------------------- first giant branch
            s.kw = 3;
            s.lum = f::lgbtf(aj, gb[1], &gb, tscls[4], tscls[5], tscls[6]);
            if mass <= zp[2] {
                s.mc = f::mcgbf(s.lum, &gb, lums[6]);
            } else {
                let tau = (aj - tscls[1]) / (tscls[2] - tscls[1]);
                let a = f::mcheif(z, mass, zp[2], zp[9]);
                let b = f::mcheif(z, mass, zp[2], zp[10]);
                s.mc = a + (b - a) * tau;
            }
            s.r = f::rgbf(z, mt, s.lum);
            rg = s.r;
            if s.mc >= mt {
                s.aj = 0.0;
                if mass > zp[2] {
                    s.mc = 0.0;
                    s.mass = mt;
                    s.kw = 7;
                    star(z, 7, s.mass, s.mt, &mut s.t);
                    go_he = true;
                } else {
                    s.mc = mt;
                    s.mass = mt;
                    s.kw = 10;
                }
            }
        } else if aj < tbagb {
            // ---------------------------------------------------- core helium burning
            let mut tscls = tscls;
            let mut lums = lums;
            let mut aj = aj;
            let mut mass = mass;
            if s.kw == 3 && mass <= zp[2] {
                mass = mt;
                s.mass = mass;
                star(z, s.kw, mass, mt, &mut s.t);
                tscls = s.t.tscls;
                lums = s.t.lums;
                aj = tscls[2];
                s.aj = aj;
            }
            let gb = s.t.gb;
            let mcx0 = if mass <= zp[2] { f::mcgbf(lums[4], &gb, lums[6]) } else { f::mcheif(z, mass, zp[2], zp[10]) };
            let tau = (aj - tscls[2]) / tscls[3];
            s.mc = mcx0 + (f::mcagbf(z, mass) - mcx0) * tau;

            if mass <= zp[2] {
                let lxx = lums[5];
                let ly = lums[7];
                let rxx = f::rzahbf(z, mt, s.mc, zp[2]);
                rg = f::rgbf(z, mt, lxx);
                let mut rmin = rg * zp[13].powf(mass / zp[2]);
                let texp = (rmin / rxx).clamp(0.4, 2.5);
                let ry = f::ragbf(z, mt, ly, zp[2]);
                let taul = if rmin < rxx {
                    (rxx / rmin).ln().powf(1.0 / 3.0)
                } else {
                    rmin = rxx;
                    0.0
                };
                let tauh = (ry / rmin).ln().powf(1.0 / 3.0);
                let tau2 = taul * (tau - 1.0) + tauh * tau;
                s.r = rmin * (tau2.abs().powi(3)).exp();
                rg += tau * (ry - rg);
                s.lum = lxx * (ly / lxx).powf(tau.powf(texp));
            } else if mass > zp[3] {
                let tau2 = f::tblf(z, mass, zp[2], zp[3]);
                let tloop = tscls[2] + tau2 * tscls[3];
                let mut rmin = f::rminf(z, mass);
                rg = f::rgbf(z, mt, lums[4]);
                let mut rxx = f::ragbf(z, mt, lums[4], zp[2]);
                rmin = rmin.min(rxx);
                if mass <= MLP {
                    let texp = (mass / MLP).ln() / (zp[3] / MLP).ln();
                    rxx = rmin * (rg / rmin).powf(texp);
                } else {
                    rxx = rmin;
                }
                let texp = (rmin / rxx).clamp(0.4, 2.5);
                s.lum = lums[4] * (lums[7] / lums[4]).powf(tau.powf(texp));
                if aj < tloop {
                    let ly = lums[4] * (lums[7] / lums[4]).powf(tau2.powf(texp));
                    let ry = f::ragbf(z, mt, ly, zp[2]);
                    let taul = if (rmin - rxx).abs() > TINY { (rxx / rmin).ln().powf(1.0 / 3.0) } else { 0.0 };
                    let tauh = if ry > rmin { (ry / rmin).ln().powf(1.0 / 3.0) } else { 0.0 };
                    let tau = (aj - tscls[2]) / (tau2 * tscls[3]);
                    let t2 = taul * (tau - 1.0) + tauh * tau;
                    s.r = rmin * (t2.abs().powi(3)).exp();
                    rg += tau * (ry - rg);
                } else {
                    s.r = f::ragbf(z, mt, s.lum, zp[2]);
                    rg = s.r;
                }
            } else {
                let tau2 = 1.0 - f::tblf(z, mass, zp[2], zp[3]);
                let tloop = tscls[2] + tau2 * tscls[3];
                if aj < tloop {
                    let tau = (tloop - aj) / (tau2 * tscls[3]);
                    s.lum = lums[5] * (lums[4] / lums[5]).powf(tau.powi(3));
                    s.r = f::rgbf(z, mt, s.lum);
                    rg = s.r;
                } else {
                    let lxx = lums[5];
                    let ly = lums[7];
                    let rxx = f::rgbf(z, mt, lxx);
                    let mut rmin = f::rminf(z, mt);
                    let texp = (rmin / rxx).clamp(0.4, 2.5);
                    let ry = f::ragbf(z, mt, ly, zp[2]);
                    let taul = if rmin < rxx {
                        (rxx / rmin).ln().powf(1.0 / 3.0)
                    } else {
                        rmin = rxx;
                        0.0
                    };
                    let tauh = (ry / rmin).ln().powf(1.0 / 3.0);
                    let tau = (aj - tloop) / (tscls[3] - (tloop - tscls[2]));
                    let t2 = taul * (tau - 1.0) + tauh * tau;
                    s.r = rmin * (t2.abs().powi(3)).exp();
                    rg = rxx + tau * (ry - rxx);
                    s.lum = lxx * (ly / lxx).powf(tau.powf(texp));
                }
            }
            if s.mc >= mt {
                s.kw = 7;
                let xx = (aj - tscls[2]) / tscls[3];
                s.mass = mt;
                star(z, 7, s.mass, s.mt, &mut s.t);
                s.aj = xx * s.t.tm;
                go_he = true;
            } else {
                s.kw = 4;
            }
        } else {
            // ---------------------------------------------------- asymptotic giant branch
            let mcbagb = f::mcagbf(z, mass);
            let mcx1 = f::mcgbtf(tbagb, gb[8], &gb, tscls[7], tscls[8], tscls[9]);
            let mut mcmax = MCH.max(0.773 * mcbagb - 0.35).max(1.05 * mcx1);
            let mut done = false;
            if aj < tscls[13] {
                mcx = f::mcgbtf(aj, gb[8], &gb, tscls[7], tscls[8], tscls[9]);
                s.mc = mcbagb;
                s.lum = f::lmcgbf(mcx, &gb);
                if mt <= s.mc {
                    // Envelope lost on the E-AGB: becomes a naked He giant.
                    s.kw = 9;
                    s.mt = s.mc;
                    s.mass = s.mt;
                    s.mc = mcx;
                    star(z, 9, s.mass, s.mt, &mut s.t);
                    let gb = s.t.gb;
                    let ts = s.t.tscls;
                    let mc = s.mc;
                    s.aj = if mc <= gb[7] {
                        ts[4] - (1.0 / ((gb[5] - 1.0) * gb[8] * gb[4])) * mc.powf(1.0 - gb[5])
                    } else {
                        ts[5] - (1.0 / ((gb[6] - 1.0) * gb[8] * gb[3])) * mc.powf(1.0 - gb[6])
                    };
                    s.aj = s.aj.max(s.t.tm);
                    go_he = true;
                    done = true;
                } else {
                    s.kw = 5;
                }
            } else {
                s.kw = 6;
                let mc = f::mcgbtf(aj, gb[2], &gb, tscls[10], tscls[11], tscls[12]);
                s.lum = f::lmcgbf(mc, &gb);
                let lambda = 0.9f64.min(0.3 + 0.001 * mass.powi(5));
                let mcxx = f::mcgbtf(tscls[13], gb[2], &gb, tscls[10], tscls[11], tscls[12]);
                let mcy = mc;
                s.mc = mcy - lambda * (mcy - mcxx);
                mcx = s.mc;
                mcmax = mt.min(mcmax);
            }
            if !done {
                s.r = f::ragbf(z, mt, s.lum, zp[2]);
                rg = s.r;
                if mcmax - mcx < TINY {
                    s.aj = 0.0;
                    s.mc = mcmax;
                    assign_remnant(s, mcbagb);
                }
            }
        }
    }

    if go_he && (7..=9).contains(&s.kw) {
        // -------------------------------------------------------- naked helium stars
        let gb = s.t.gb;
        let ts = s.t.tscls;
        let tm = s.t.tm;
        let lums = s.t.lums;
        rzams = f::rzhef(s.mt);
        let rxz = rzams;
        if s.aj < tm {
            s.kw = 7;
            let tau = s.aj / tm;
            let lt = f::lgbtf(tm, gb[8], &gb, ts[4], ts[5], ts[6]);
            s.mc = tau * f::mcgbf(lt, &gb, lums[6]);
            let am = 0.0f64.max(0.85 - 0.08 * s.mass);
            s.lum = lums[1] * (1.0 + 0.45 * tau + am * tau * tau);
            let am = 0.0f64.max(0.4 - 0.22 * s.mt.log10());
            s.r = rxz * (1.0 + am * (tau - tau.powi(6)));
            rg = rxz;
            if s.mt < zp[10] {
                s.kw = 10;
            }
        } else {
            s.kw = 8;
            s.lum = f::lgbtf(s.aj, gb[8], &gb, ts[4], ts[5], ts[6]);
            s.r = f::rhehgf(s.mt, s.lum, rxz, lums[2]);
            rg = f::rhegbf(s.lum);
            if s.r >= rg {
                s.kw = 9;
                s.r = rg;
            }
            s.mc = f::mcgbf(s.lum, &gb, lums[6]);
        }
        if s.kw != 10 {
            mtc = s.mt.min(1.45 * s.mt - 0.31);
            let mcmax = mtc.min(MCH.max(0.773 * s.mass - 0.35));
            if mcmax - s.mc < TINY {
                s.aj = 0.0;
                s.mc = mcmax;
                let mcbagb = s.mass;
                assign_remnant(s, mcbagb);
                if s.kw == 11 {
                    s.mt = s.mc.max((s.mc + 0.31) / 1.45);
                }
            }
        }
    } else if (7..=9).contains(&s.kw) && !go_he {
        // not reachable
    }

    remnant_hrdiag(z, s);

    // ------------------------------------------------------------ core radius
    let kw = s.kw;
    let mass = s.mass;
    let mc = s.mc;
    let mut tau = 0.0;
    if kw <= 1 || kw == 7 {
        s.rc = 0.0;
    } else if kw <= 3 {
        if mass > zp[2] {
            lx = f::lzhef(mc);
            rx = f::rzhef(mc);
            s.rc = rx;
        } else {
            lx = 635.0 * mc * zp[14] / (AHE * 0.1).powf(1.4);
            rx = wd_radius(mc);
            s.rc = 5.0 * rx;
        }
    } else if kw == 4 {
        tau = (s.aj - s.t.tscls[2]) / s.t.tscls[3];
        let mut tk = StarTimes::default();
        star(z, 7, mc, mc, &mut tk);
        let am = 0.0f64.max(0.85 - 0.08 * mc);
        lx = tk.lums[1] * (1.0 + 0.45 * tau + am * tau * tau);
        rx = f::rzhef(mc);
        let am = 0.0f64.max(0.4 - 0.22 * mc.log10());
        rx *= 1.0 + am * (tau - tau.powi(6));
        s.rc = rx;
    } else if kw == 5 {
        let tbagb = s.t.tscls[2] + s.t.tscls[3];
        if s.t.tn > tbagb {
            tau = 3.0 * (s.aj - tbagb) / (s.t.tn - tbagb);
        }
        let mut tk = StarTimes::default();
        star(z, 9, mc, mc, &mut tk);
        lx = f::lmcgbf(mcx, &tk.gb);
        if tau < 1.0 {
            lx = tk.lums[2] * (lx / tk.lums[2]).powf(tau);
        }
        rx = f::rzhef(mc);
        rx = f::rhehgf(mc, lx, rx, tk.lums[2]).min(f::rhegbf(lx));
        s.rc = rx;
    } else if kw <= 9 {
        lx = 635.0 * mc * zp[14] / (ACO * 0.1).powf(1.4);
        rx = wd_radius(mc);
        s.rc = 5.0 * rx;
    } else {
        s.rc = s.r;
        s.menv = 1.0e-10;
        s.renv = 1.0e-10;
        s.k2 = 0.21;
    }

    // ------------------------------------------------------------ small envelopes
    if (2..=9).contains(&kw) && kw != 7 {
        let mut mew = ((s.mt - mc) / s.mt) * 5.0f64.min(1.2f64.max((s.lum / LUM0).powf(KAP)));
        if kw >= 8 {
            mew = ((mtc - mc) / mtc) * 5.0;
        }
        if mew < 1.0 {
            let xx = f::lpertf(s.mt, mew);
            s.lum = lx * (s.lum / lx).powf(xx);
            let xx = if s.r <= rx { 0.0 } else { f::rpertf(s.mt, mew, s.r, rx) };
            s.r = rx * (s.r / rx).powf(xx);
        }
        s.rc = s.rc.min(s.r);
    }

    s.rg = rg;
    if kw < 10 {
        mrenv(s, rzams, rtms, rg);
    }
}

/// Mass and depth of the convective envelope (Hurley, Tout & Pols 2002).
fn mrenv(s: &mut StarState, rzams: f64, rtms: f64, rg: f64) {
    let kw = s.kw;
    let (mass, mt, mc, lum, rad, rc, aj, tm) = (s.mass, s.mt, s.mc, s.lum, s.r, s.rc, s.aj, s.t.tm);
    let (ltms, lbgb, lhei) = (s.t.lums[2], s.t.lums[3], s.t.lums[4]);
    let logm = mass.log10();
    let a = 0.81f64.min(0.68f64.max(0.68 + 0.4 * logm));
    let c = (-2.5f64).max((-1.5f64).min(-2.5 + 5.0 * logm));
    let d = -0.1;
    let e = 0.025;
    let mut k2z = 0.21f64.min((0.09 - 0.27 * logm).max(0.037 + 0.033 * logm));
    if logm > 1.3 {
        k2z -= 0.055 * (logm - 1.3).powi(2);
    }
    let k2bgb = 0.15f64.min((0.147 + 0.03 * logm).min(0.162 - 0.04 * logm));
    let k2g = if (3..=6).contains(&kw) {
        let logmt = mt.log10();
        let ff = 0.208 + 0.125 * logmt - 0.035 * logmt * logmt;
        let b = 1.0e4 * mt.powf(1.5) / (1.0 + 0.1 * mt.powf(1.5));
        let x = ((lum - lbgb) / b).powi(2);
        let y = (ff - 0.033 * lbgb.log10()) / k2bgb - 1.0;
        (ff - 0.033 * lum.log10() + 0.4 * x) / (1.0 + y * (lbgb / lum) + x)
    } else if kw == 9 {
        let b = 3.0e4 * mt.powf(1.5);
        let x = (lum / b - 0.5).max(0.0).powi(2);
        (k2bgb + 0.4 * x) / (1.0 + 0.4 * x)
    } else {
        k2bgb
    };
    let (menvg, renvg) = if kw <= 2 {
        (0.5, 0.65)
    } else if kw == 3 && lum < 3.0 * lbgb {
        let x = 3.0f64.min(lhei / lbgb);
        let tau = ((x - lum / lbgb) / (x - 1.0)).clamp(0.0, 1.0);
        (1.0 - 0.5 * tau * tau, 1.0 - 0.35 * tau * tau)
    } else {
        (1.0, 1.0)
    };
    let (mut menv, mut renv, mut k2e);
    if rad < rg {
        k2e = if kw <= 6 {
            (k2z - e) * (rad / rzams).powf(c) + e * (rad / rzams).powf(d)
        } else if kw == 7 {
            0.08 - 0.03 * (aj / tm)
        } else {
            0.08 * rzams / rad
        };
        let mut tebgb = 0.0;
        let tauenv = if kw <= 2 {
            let teff = (lum.sqrt() / rad).sqrt();
            tebgb = (lbgb.sqrt() / rg).sqrt();
            ((tebgb / teff - a) / (1.0 - a)).clamp(0.0, 1.0)
        } else {
            (((rad / rg).sqrt() - a) / (1.0 - a)).clamp(0.0, 1.0)
        };
        if tauenv > 0.0 {
            menv = menvg * tauenv.powi(5);
            renv = renvg * tauenv.powf(1.25);
            if kw <= 1 {
                let x = ((0.1 - logm) / 0.55).clamp(0.0, 1.0);
                let menvz = 0.18 * x + 0.82 * x.powi(5);
                let renvz = 0.4 * x.powf(0.25) + 0.6 * x.powi(10);
                let y = 2.0 + 8.0 * x;
                let tetms = (ltms.sqrt() / rtms).sqrt();
                let tautms = ((tebgb / tetms - a) / (1.0 - a)).clamp(0.0, 1.0);
                let menvt = menvg * tautms.powi(5);
                let renvt = renvg * tautms.powf(1.25);
                let tau = aj / tm;
                if tautms > 0.0 {
                    menv = menvz + tau.powf(y) * menv * (menvt - menvz) / menvt;
                    renv = renvz + tau.powf(y) * renv * (renvt - renvz) / renvt;
                } else {
                    menv = 0.0;
                    renv = 0.0;
                }
                k2e += tau.powf(y) * tauenv.powi(3) * (k2g - k2e);
            } else {
                k2e += tauenv.powi(3) * (k2g - k2e);
            }
        } else {
            menv = 0.0;
            renv = 0.0;
        }
    } else {
        menv = menvg;
        renv = renvg;
        k2e = k2g;
    }
    menv *= mt - mc;
    renv *= rad - rc;
    s.menv = menv.max(1.0e-10);
    s.renv = renv.max(1.0e-10);
    s.k2 = k2e;
}
