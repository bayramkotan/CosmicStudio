//! Metallicity-dependent constants (`zcnsts` of the SSE package).
//!
//! All arrays are 1-based to keep a one-to-one match with the equation and
//! coefficient numbering of Hurley, Pols & Tout (2000).

use super::coeffs::{XG, XH, XL, XR, XT, XZ};
use super::funcs as f;
use super::star::{star, StarTimes};

/// Metallicity the fitting formulae are normalised to (ζ = log10(Z / 0.02)).
pub const ZSUN_FIT: f64 = 0.02;

/// Metallicity-dependent parameter set shared by every formula.
#[derive(Clone, Debug)]
pub struct Metallicity {
    /// Metal mass fraction Z.
    pub z: f64,
    /// zpars(1..=14): Mhook, MHeF, MFGB, Mup, Mec, log D, x(Rgb), x(tMS), McHeIf(BGB), McHeIf(HeI), X, Y, rmin constant, Z^0.4.
    pub zpars: [f64; 21],
    /// Main-sequence coefficients (common block MSCFF).
    pub msp: [f64; 201],
    /// Giant-branch coefficients (common block GBCFF).
    pub gbp: [f64; 201],
}

#[inline]
fn poly(x: f64, c: &[f64]) -> f64 {
    c.iter().rev().fold(0.0, |acc, &v| acc * x + v)
}

impl Metallicity {
    /// Build every metallicity-dependent coefficient for `z` (valid 1e-4 ≤ Z ≤ 0.03).
    pub fn new(z: f64) -> Self {
        let z = z.clamp(1.0e-4, 0.03);
        let mut zp = [0.0f64; 21];
        let mut msp = [0.0f64; 201];
        let mut gbp = [0.0f64; 201];

        let lzs = (z / ZSUN_FIT).log10();
        let dlzs = 1.0 / (z * 10f64.ln());
        let lz = z.log10();
        let lzd = lzs + 1.0;
        let c = [3.040581e-01, 8.049509e-02, 8.967485e-02, 8.780198e-02, 2.219170e-02];

        zp[1] = 1.0185 + lzs * (0.16015 + lzs * 0.0892);
        zp[2] = 1.995 + lzs * (0.25 + lzs * 0.087);
        zp[3] = 16.5 * z.powf(0.06) / (1.0 + (1.0e-4 / z).powf(1.27));
        zp[4] = (6.11044 + 1.02167 * lzs).max(5.0);
        zp[5] = zp[4] + 1.8;
        zp[6] = 5.37 + lzs * 0.135;
        zp[7] = poly(lzs, &c);
        zp[8] = 0.95f64.max((0.95 - (10.0 / 3.0) * (z - 0.01)).max((0.99f64).min(0.98 - (100.0 / 7.0) * (z - 0.001))));

        let p5 = |i: usize| poly(lzs, &XZ[i..i + 5]);
        // Lzams
        msp[1] = p5(1);
        msp[2] = p5(6);
        msp[3] = p5(11);
        msp[4] = p5(16);
        msp[5] = p5(21);
        msp[6] = p5(26);
        msp[7] = p5(31);
        // Rzams
        msp[8] = p5(36);
        msp[9] = p5(41);
        msp[10] = p5(46);
        msp[11] = p5(51);
        msp[12] = p5(56);
        msp[13] = XZ[61];
        msp[14] = p5(62);
        msp[15] = p5(67);
        msp[16] = p5(72);
        // Tbgb
        let t4 = |i: usize| poly(lzs, &XT[i..i + 4]);
        msp[17] = t4(1);
        msp[18] = t4(5);
        msp[19] = t4(9);
        msp[20] = t4(13);
        msp[21] = XT[17];
        // dTbgb/dz
        msp[117] = dlzs * (XT[2] + lzs * (2.0 * XT[3] + 3.0 * lzs * XT[4]));
        msp[118] = dlzs * (XT[6] + lzs * (2.0 * XT[7] + 3.0 * lzs * XT[8]));
        msp[119] = dlzs * (XT[10] + lzs * (2.0 * XT[11] + 3.0 * lzs * XT[12]));
        msp[120] = dlzs * (XT[14] + lzs * (2.0 * XT[15] + 3.0 * lzs * XT[16]));
        // Thook
        msp[22] = t4(18);
        msp[23] = XT[22];
        msp[24] = t4(23);
        msp[25] = t4(27);
        msp[26] = XT[31];
        // Ltms
        let l5 = |i: usize| poly(lzs, &XL[i..i + 5]);
        let l4 = |i: usize| poly(lzs, &XL[i..i + 4]);
        msp[27] = l5(1);
        msp[28] = l5(6);
        msp[29] = l4(11);
        msp[30] = l5(15);
        msp[27] *= msp[30];
        msp[28] *= msp[30];
        msp[31] = l4(20);
        msp[32] = l4(24);
        // Lalpha
        let m2 = 2.0f64;
        msp[33] = l4(28);
        msp[34] = l4(32);
        msp[35] = l4(36);
        msp[36] = l4(40);
        msp[37] = 0.9f64.max(1.1064 + lzs * (0.415 + 0.18 * lzs));
        msp[38] = 1.0f64.max(1.19 + lzs * (0.377 + 0.176 * lzs));
        if z > 0.01 {
            msp[37] = msp[37].min(1.0);
            msp[38] = msp[38].min(1.1);
        }
        msp[39] = 0.145f64.max(0.0977 - lzs * (0.231 + 0.0753 * lzs));
        msp[40] = (0.24 + lzs * (0.18 + 0.595 * lzs)).min(0.306 + 0.053 * lzs);
        msp[41] = (0.33 + lzs * (0.132 + 0.218 * lzs)).min(0.3625 + 0.062 * lzs);
        msp[42] = (msp[33] + msp[34] * m2.powf(msp[36])) / (m2.powf(0.4) + msp[35] * m2.powf(1.9));
        // Lbeta
        msp[43] = l5(44);
        msp[44] = l5(49);
        msp[45] = poly(lzs, &XL[54..57]);
        msp[46] = (1.5135 + 0.3769 * lzs).min(1.4);
        msp[46] = (0.6355 - 0.4192 * lzs).max(1.25f64.max(msp[46]));
        // Lhook
        msp[47] = l4(57);
        msp[48] = l4(61);
        msp[49] = l4(65);
        msp[50] = l4(69);
        msp[51] = (1.5135 + 0.3769 * lzs).min(1.4);
        msp[51] = (0.6355 - 0.4192 * lzs).max(1.25f64.max(msp[51]));
        // Rtms
        let r5 = |i: usize| poly(lzs, &XR[i..i + 5]);
        let r4 = |i: usize| poly(lzs, &XR[i..i + 4]);
        msp[52] = r5(1);
        msp[53] = r5(6);
        msp[54] = r5(11);
        msp[55] = r4(16);
        msp[56] = r4(20);
        msp[52] *= msp[54];
        msp[53] *= msp[54];
        msp[57] = XR[24];
        msp[58] = r4(25);
        msp[59] = r4(29);
        msp[60] = r4(33);
        msp[61] = r4(37);
        msp[62] = (0.097 - 0.1072 * (lz + 3.0)).max(0.097f64.max(0.1461f64.min(0.1461 + 0.1237 * (lz + 2.0))));
        msp[62] = 10f64.powf(msp[62]);
        let m2 = msp[62] + 0.1;
        msp[63] = (msp[52] + msp[53] * msp[62].powf(msp[55])) / (msp[54] + msp[62].powf(msp[56]));
        msp[64] = (msp[57] * m2.powi(3) + msp[58] * m2.powf(msp[61]) + msp[59] * m2.powf(msp[61] + 1.5))
            / (msp[60] + m2.powi(5));
        // Ralpha
        msp[65] = r4(41);
        msp[66] = r4(45);
        msp[67] = r4(49);
        msp[68] = r4(53);
        msp[69] = r5(57);
        msp[70] = 0.9f64.max(1.0f64.min(1.116 + 0.166 * lzs));
        msp[71] = (1.477 + 0.296 * lzs).max(1.6f64.min(-0.308 - 1.046 * lzs));
        msp[71] = 0.8f64.max((0.8 - 2.0 * lzs).min(msp[71]));
        msp[72] = poly(lzs, &XR[62..65]);
        msp[73] = 0.065f64.max(0.0843 - lzs * (0.0475 + 0.0352 * lzs));
        msp[74] = 0.0736 + lzs * (0.0749 + 0.04426 * lzs);
        if z < 0.004 {
            msp[74] = msp[74].min(0.055);
        }
        msp[75] = 0.091f64.max(0.121f64.min(0.136 + 0.0352 * lzs));
        msp[76] = (msp[65] * msp[71].powf(msp[67])) / (msp[66] + msp[71].powf(msp[68]));
        if msp[70] > msp[71] {
            msp[70] = msp[71];
            msp[75] = msp[76];
        }
        // Rbeta
        msp[77] = r4(65);
        msp[78] = r4(69);
        msp[79] = r4(73);
        msp[80] = r4(77);
        msp[81] = XR[81] + lzs * (XR[82] + lzs * lzs * XR[83]);
        if z > 0.01 {
            msp[81] = msp[81].max(0.95);
        }
        msp[82] = 1.4f64.max(1.6f64.min(1.6 + lzs * (0.764 + 0.3322 * lzs)));
        // Rgamma
        msp[83] = r4(84).max(poly(lzs, &XR[96..99]));
        msp[84] = 0.0f64.min(r4(88));
        msp[84] = msp[84].max(poly(lzs, &XR[99..102]));
        msp[85] = r4(92);
        msp[85] = 0.0f64.max(msp[85].min(7.454 + 9.046 * lzs));
        msp[86] = (XR[102] + lzs * XR[103]).min(2.0f64.max(-13.3 - 18.6 * lzs));
        msp[87] = 1.5f64.min(0.4f64.max(2.493 + 1.1475 * lzs));
        msp[88] = 1.0f64.max(1.27f64.min(0.8109 - 0.6282 * lzs));
        msp[88] = msp[88].max(0.6355 - 0.4192 * lzs);
        msp[89] = 5.855420e-02f64.max(-0.2711 - lzs * (0.5756 + 0.0838 * lzs));
        // Rhook
        msp[90] = r4(104);
        msp[91] = r4(108);
        msp[92] = r4(112);
        msp[93] = r4(116);
        msp[94] = 1.25f64.min(1.1f64.max(1.9848 + lzs * (1.1386 + 0.3564 * lzs)));
        msp[95] = 0.063 + lzs * (0.0481 + 0.00984 * lzs);
        msp[96] = 1.3f64.min(0.45f64.max(1.2 + 2.45 * lzs));
        // Lneta
        msp[97] = if z > 0.0009 { 10.0 } else { 20.0 };

        // Lbgb
        let g4 = |i: usize| poly(lzs, &XG[i..i + 4]);
        let g3 = |i: usize| poly(lzs, &XG[i..i + 3]);
        gbp[1] = g4(1);
        gbp[2] = g4(5);
        gbp[3] = g4(9);
        gbp[4] = g4(13);
        gbp[5] = g3(17);
        gbp[6] = g3(20);
        gbp[3] = gbp[3].powf(gbp[6]);
        gbp[7] = XG[23];
        gbp[8] = XG[24];
        // Lbagb
        gbp[9] = g3(25);
        gbp[10] = g3(28);
        gbp[11] = 15.0;
        gbp[12] = g4(31);
        gbp[13] = g4(35);
        gbp[14] = g4(39);
        gbp[15] = XG[43] + lzs * XG[44];
        gbp[12] = gbp[12].powf(gbp[15]);
        gbp[14] = gbp[14].powf(gbp[15]);
        gbp[16] = 1.0;
        // Rgb
        gbp[17] = 10f64.powf(-4.6739 - 0.9394 * lz);
        gbp[17] = gbp[17].max(-0.04167 + 55.67 * z);
        gbp[17] = gbp[17].min(0.4771 - 9329.21 * z.powf(2.94));
        gbp[18] = 0.54f64.min(0.397 + lzs * (0.28826 + 0.5293 * lzs));
        gbp[19] = (-0.1451f64).max(-2.2794 - lz * (1.5175 + 0.254 * lz));
        gbp[19] = 10f64.powf(gbp[19]);
        if z > 0.004 {
            gbp[19] = gbp[19].max(0.7307 + 14265.1 * z.powf(3.395));
        }
        gbp[20] = poly(lzs, &XG[45..51]);
        gbp[21] = poly(lzs, &XG[51..56]);
        gbp[22] = poly(lzs, &XG[56..62]);
        gbp[23] = poly(lzs, &XG[62..67]);
        // Ragb
        gbp[24] = (0.99164 - 743.123 * z.powf(2.83)).min(1.0422 + lzs * (0.13156 + 0.045 * lzs));
        gbp[25] = poly(lzs, &XG[67..73]);
        gbp[26] = poly(lzs, &XG[73..78]);
        gbp[27] = poly(lzs, &XG[78..84]);
        gbp[28] = poly(lzs, &XG[84..89]);
        gbp[29] = poly(lzs, &XG[89..95]);
        gbp[30] = poly(lzs, &XG[95..101]);
        let m1 = zp[2] - 0.2;
        gbp[31] = gbp[29] + gbp[30] * m1;
        gbp[32] = (gbp[25] / zp[2].powf(gbp[26])).min(gbp[27] / zp[2].powf(gbp[28]));
        // Mchei
        gbp[33] = XG[101].powi(4);
        gbp[34] = XG[102] * 4.0;
        // Mcagb
        gbp[35] = g4(103);
        gbp[36] = g4(107);
        gbp[37] = XG[111] + lzs * XG[112];
        gbp[35] = gbp[35].powi(4);
        gbp[36] *= 4.0;
        gbp[37] = gbp[37].powi(4);
        // Lhei
        gbp[38] = XH[1] + lzs * XH[2];
        gbp[39] = XH[3] + lzs * XH[4];
        gbp[40] = XH[5];
        gbp[41] = -1.0;
        let h3 = |i: usize| poly(lzs, &XH[i..i + 3]);
        let h4 = |i: usize| poly(lzs, &XH[i..i + 4]);
        gbp[42] = h3(6);
        gbp[43] = h3(9);
        gbp[44] = h3(12);
        gbp[42] = gbp[42].powi(2);
        gbp[44] = gbp[44].powi(2);
        // Lhe
        gbp[45] = h3(15);
        gbp[46] = if lzs > -1.0 { 1.0 - XH[19] * (lzs + 1.0).powf(XH[18]) } else { 1.0 };
        gbp[47] = h3(20);
        gbp[48] = h3(23);
        gbp[45] = gbp[45].powf(gbp[48]);
        gbp[47] = gbp[47].powf(gbp[48]);
        gbp[46] = gbp[46] / zp[3].powf(0.1) + (gbp[46] * gbp[47] - gbp[45]) / zp[3].powf(gbp[48] + 0.1);
        // Rmin
        gbp[49] = h4(26);
        gbp[50] = h4(30);
        gbp[51] = h4(34);
        gbp[52] = 5.0 + XH[38] * z.powf(XH[39]);
        gbp[53] = h4(40);
        gbp[49] = gbp[49].powf(gbp[53]);
        gbp[51] = gbp[51].powf(2.0 * gbp[53]);
        // The
        gbp[54] = h4(44);
        gbp[55] = h3(48).max(1.0);
        gbp[56] = XH[51];
        gbp[57] = -1.0;
        gbp[58] = h4(52);
        gbp[59] = h4(56);
        gbp[60] = h4(60);
        gbp[61] = XH[64] + lzs * XH[65];
        gbp[58] = gbp[58].powf(gbp[61]);
        gbp[60] = gbp[60].powi(5);
        // Tbl
        let dum1 = zp[2] / zp[3];
        gbp[62] = XH[66] + lzs * XH[67];
        gbp[62] = -gbp[62] * dum1.log10();
        gbp[63] = XH[68];
        gbp[64] = if lzd > 0.0 { 1.0 - lzd * (XH[69] + lzd * (XH[70] + lzd * XH[71])) } else { 1.0 };
        gbp[65] = 1.0 - gbp[64] * dum1.powf(gbp[63]);
        gbp[66] = 1.0 - lzd * (XH[77] + lzd * (XH[78] + lzd * XH[79]));
        gbp[67] = h4(72);
        gbp[68] = XH[76];
        // Lzahb
        gbp[69] = h3(80);
        gbp[70] = h3(83);
        gbp[71] = 15.0;
        gbp[72] = XH[86];
        gbp[73] = XH[87];
        // Rzahb
        gbp[75] = h4(88);
        gbp[76] = h4(92);
        gbp[77] = h4(96);

        let mut met = Metallicity { z, zpars: zp, msp, gbp };

        // finish Lbagb
        let mhefl = 0.0;
        let lx = f::lbagbf(&met, met.zpars[2], mhefl);
        met.gbp[16] = lx;
        // finish LHeI
        let dum1 = 0.0;
        let lhefl = f::lheif(&met, met.zpars[2], mhefl);
        met.gbp[41] = (met.gbp[38] * met.zpars[2].powf(met.gbp[39]) - lhefl) / ((met.zpars[2] * met.gbp[40]).exp() * lhefl);
        // finish THe
        let thefl = f::thef(&met, met.zpars[2], dum1, mhefl) * f::tbgbf(&met, met.zpars[2]);
        met.gbp[57] = (thefl - met.gbp[54]) / (met.gbp[54] * (met.gbp[56] * met.zpars[2]).exp());
        // finish Tblf
        let rb = f::ragbf(&met, met.zpars[3], f::lheif(&met, met.zpars[3], met.zpars[2]), mhefl);
        let rr = (1.0 - f::rminf(&met, met.zpars[3]) / rb).max(1.0e-12);
        met.gbp[66] /= met.zpars[3].powf(met.gbp[67]) * rr.powf(met.gbp[68]);
        // finish Lzahb
        met.gbp[74] = lhefl * f::lhef(&met, met.zpars[2]);

        let mut t = StarTimes::default();
        let m_hef = met.zpars[2];
        star(&met, 0, m_hef, m_hef, &mut t);
        met.zpars[9] = f::mcgbf(t.lums[3], &t.gb, t.lums[6]);
        met.zpars[10] = f::mcgbf(t.lums[4], &t.gb, t.lums[6]);
        met.zpars[11] = 0.76 - 3.0 * z;
        met.zpars[12] = 0.24 + 2.0 * z;
        met.zpars[13] = f::rminf(&met, met.zpars[2])
            / f::rgbf(&met, met.zpars[2], f::lzahbf(&met, met.zpars[2], met.zpars[9], met.zpars[2]));
        met.zpars[14] = z.powf(0.4);
        met
    }
}
