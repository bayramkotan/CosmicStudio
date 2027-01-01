//! Interior structure: Lane–Emden polytropes, the Eddington standard model and
//! nuclear energy-generation rates.
//!
//! The interior view is a polytropic model scaled to the star's current mass
//! and radius. It is a textbook approximation (Chandrasekhar 1939; Kippenhahn,
//! Weigert & Weiss 2012), not a solution of the full structure equations.

use serde::Serialize;

/// Gravitational constant (cgs).
pub const G: f64 = 6.674_30e-8;
/// Solar mass (g), radius (cm) and luminosity (erg/s), IAU 2015 nominal.
pub const MSUN: f64 = 1.988_409_87e33;
pub const RSUN: f64 = 6.957e10;
pub const LSUN: f64 = 3.828e33;
/// Boltzmann constant (erg/K), atomic mass unit (g), radiation constant (erg cm⁻³ K⁻⁴).
pub const KB: f64 = 1.380_649e-16;
pub const MU_AMU: f64 = 1.660_539_07e-24;
pub const ARAD: f64 = 7.565_723e-15;

/// Numerical solution θ(ξ) of the Lane–Emden equation of index `n`.
#[derive(Clone, Debug, Serialize)]
pub struct Polytrope {
    pub n: f64,
    pub xi: Vec<f64>,
    pub theta: Vec<f64>,
    pub dtheta: Vec<f64>,
    /// First zero ξ₁ of θ.
    pub xi1: f64,
    /// −ξ₁² θ'(ξ₁).
    pub mass_constant: f64,
    /// Central-to-mean density ratio ρc / ρ̄.
    pub density_contrast: f64,
}

fn le_rhs(n: f64, xi: f64, y: [f64; 2]) -> [f64; 2] {
    let th = y[0].max(0.0);
    [y[1], -th.powf(n) - 2.0 * y[1] / xi]
}

/// Integrate the Lane–Emden equation  (1/ξ²) d/dξ (ξ² dθ/dξ) = −θⁿ  with RK4 (0 ≤ n < 5).
pub fn lane_emden(n: f64, h: f64) -> Polytrope {
    let n = n.clamp(0.0, 4.95);
    let h = h.clamp(1e-5, 0.05);
    // Series start: θ ≈ 1 − ξ²/6 + n ξ⁴/120.
    let mut xi: f64 = 1.0e-4;
    let mut y = [1.0 - xi * xi / 6.0 + n * xi.powi(4) / 120.0, -xi / 3.0 + n * xi.powi(3) / 30.0];
    let (mut xs, mut ts, mut ds) = (vec![0.0], vec![1.0], vec![0.0]);
    loop {
        let k1 = le_rhs(n, xi, y);
        let k2 = le_rhs(n, xi + h / 2.0, [y[0] + h / 2.0 * k1[0], y[1] + h / 2.0 * k1[1]]);
        let k3 = le_rhs(n, xi + h / 2.0, [y[0] + h / 2.0 * k2[0], y[1] + h / 2.0 * k2[1]]);
        let k4 = le_rhs(n, xi + h, [y[0] + h * k3[0], y[1] + h * k3[1]]);
        let yn = [
            y[0] + h / 6.0 * (k1[0] + 2.0 * k2[0] + 2.0 * k3[0] + k4[0]),
            y[1] + h / 6.0 * (k1[1] + 2.0 * k2[1] + 2.0 * k3[1] + k4[1]),
        ];
        if yn[0] <= 0.0 {
            // Linear interpolation for the surface.
            let f = y[0] / (y[0] - yn[0]);
            let xi1 = xi + f * h;
            let d1 = y[1] + f * (yn[1] - y[1]);
            xs.push(xi1);
            ts.push(0.0);
            ds.push(d1);
            let mc = -xi1 * xi1 * d1;
            let contrast = -xi1 / (3.0 * d1);
            return Polytrope { n, xi: xs, theta: ts, dtheta: ds, xi1, mass_constant: mc, density_contrast: contrast };
        }
        xi += h;
        y = yn;
        xs.push(xi);
        ts.push(y[0]);
        ds.push(y[1]);
        if xi > 50.0 {
            let d1 = y[1];
            return Polytrope {
                n,
                xi1: xi,
                mass_constant: -xi * xi * d1,
                density_contrast: -xi / (3.0 * d1),
                xi: xs,
                theta: ts,
                dtheta: ds,
            };
        }
    }
}

/// pp-chain energy generation (erg g⁻¹ s⁻¹); ρ in g cm⁻³, T in K.
pub fn eps_pp(rho: f64, t: f64, x: f64) -> f64 {
    let t6 = t / 1e6;
    if t6 < 1.0 || x <= 0.0 {
        return 0.0;
    }
    2.38e6 * rho * x * x * t6.powf(-2.0 / 3.0) * (-33.80 * t6.powf(-1.0 / 3.0)).exp()
}

/// CNO-cycle energy generation (erg g⁻¹ s⁻¹); `xcno` is the CNO mass fraction.
pub fn eps_cno(rho: f64, t: f64, x: f64, xcno: f64) -> f64 {
    let t6 = t / 1e6;
    if t6 < 5.0 || x <= 0.0 {
        return 0.0;
    }
    8.67e27 * rho * x * xcno * t6.powf(-2.0 / 3.0) * (-152.28 * t6.powf(-1.0 / 3.0)).exp()
}

/// Triple-alpha energy generation (erg g⁻¹ s⁻¹).
pub fn eps_3alpha(rho: f64, t: f64, y: f64) -> f64 {
    let t8 = t / 1e8;
    if t8 < 0.3 || y <= 0.0 {
        return 0.0;
    }
    5.09e11 * rho * rho * y.powi(3) * t8.powi(-3) * (-44.027 / t8).exp()
}

/// Radial profile of a polytropic star.
#[derive(Clone, Debug, Serialize)]
pub struct Profile {
    pub n: f64,
    pub mass: f64,
    pub radius: f64,
    /// r / R.
    pub r: Vec<f64>,
    /// m(r) / M.
    pub m: Vec<f64>,
    /// Density (g cm⁻³).
    pub rho: Vec<f64>,
    /// Temperature (K), from the ideal gas + radiation (Eddington β).
    pub temperature: Vec<f64>,
    /// Pressure (dyn cm⁻²).
    pub pressure: Vec<f64>,
    /// pp + CNO + 3α energy generation (erg g⁻¹ s⁻¹).
    pub epsilon: Vec<f64>,
    pub eps_pp: Vec<f64>,
    pub eps_cno: Vec<f64>,
    pub eps_3alpha: Vec<f64>,
    pub central_density: f64,
    pub central_temperature: f64,
    pub central_pressure: f64,
    /// Gas-pressure fraction β of the Eddington standard model.
    pub beta: f64,
    /// Luminosity implied by the nuclear rates integrated over the model (L☉).
    pub nuclear_luminosity: f64,
}

/// Eddington standard model: solve 1 − β = 0.003 (M/M☉)² μ⁴ β⁴ for β.
pub fn eddington_beta(mass: f64, mu: f64) -> f64 {
    let c = 0.002_98 * mass * mass * mu.powi(4);
    let mut b = 0.9f64;
    for _ in 0..80 {
        let f = c * b.powi(4) + b - 1.0;
        let df = 4.0 * c * b.powi(3) + 1.0;
        b = (b - f / df).clamp(1e-6, 1.0);
    }
    b
}

/// Build an n-polytrope interior for a star of `mass` (M☉) and `radius` (R☉)
/// with hydrogen fraction `x` and metallicity `z`. `n = 3` gives the Eddington model.
pub fn interior(mass: f64, radius: f64, x: f64, z: f64, n: f64, points: usize) -> Profile {
    let poly = lane_emden(n, 1e-3);
    let x = x.clamp(0.0, 1.0);
    let y = (1.0 - x - z).max(0.0);
    let mu = 1.0 / (2.0 * x + 0.75 * y + 0.5 * z);
    let beta = eddington_beta(mass, mu);
    let m = mass * MSUN;
    let r = radius * RSUN;
    let rho_mean = m / (4.0 / 3.0 * std::f64::consts::PI * r.powi(3));
    let rho_c = poly.density_contrast * rho_mean;
    let wn = 1.0 / (4.0 * std::f64::consts::PI * (n + 1.0) * poly.dtheta.last().unwrap().powi(2));
    let p_c = wn * G * m * m / r.powi(4);
    let t_c = beta * mu * MU_AMU * p_c / (KB * rho_c);

    let points = points.clamp(16, 4000);
    let (mut rr, mut mm, mut rho, mut tt, mut pp, mut eps, mut e1, mut e2, mut e3) =
        (vec![], vec![], vec![], vec![], vec![], vec![], vec![], vec![], vec![]);
    let xcno = 0.7 * z;
    let mut lnuc = 0.0;
    let mut last = (0.0f64, 0.0f64);
    for k in 0..points {
        let frac = k as f64 / (points - 1) as f64;
        let xi = frac * poly.xi1;
        let idx = poly.xi.partition_point(|&v| v < xi).min(poly.xi.len() - 1);
        let (th, dth) = if idx == 0 {
            (1.0, 0.0)
        } else {
            let (x0, x1) = (poly.xi[idx - 1], poly.xi[idx]);
            let f = if x1 > x0 { (xi - x0) / (x1 - x0) } else { 0.0 };
            (
                poly.theta[idx - 1] + f * (poly.theta[idx] - poly.theta[idx - 1]),
                poly.dtheta[idx - 1] + f * (poly.dtheta[idx] - poly.dtheta[idx - 1]),
            )
        };
        let th = th.max(0.0);
        let d = rho_c * th.powf(n);
        let p = p_c * th.powf(n + 1.0);
        let t = t_c * th;
        let mfrac = ((-xi * xi * dth) / poly.mass_constant).max(mm.last().copied().unwrap_or(0.0));
        let a = eps_pp(d, t, x);
        let b = eps_cno(d, t, x, xcno);
        let c = eps_3alpha(d, t, y);
        let e = a + b + c;
        let mcur = mfrac.clamp(0.0, 1.0) * m;
        lnuc += 0.5 * (e + last.1) * (mcur - last.0).max(0.0);
        last = (mcur, e);
        rr.push(frac);
        mm.push(mfrac.clamp(0.0, 1.0));
        rho.push(d);
        tt.push(t);
        pp.push(p);
        eps.push(e);
        e1.push(a);
        e2.push(b);
        e3.push(c);
    }
    Profile {
        n,
        mass,
        radius,
        r: rr,
        m: mm,
        rho,
        temperature: tt,
        pressure: pp,
        epsilon: eps,
        eps_pp: e1,
        eps_cno: e2,
        eps_3alpha: e3,
        central_density: rho_c,
        central_temperature: t_c,
        central_pressure: p_c,
        beta,
        nuclear_luminosity: lnuc / LSUN,
    }
}
