use cosmicstudio::{evolve, interior, lane_emden, spectral_type, zams, Options, Phase};

fn close(a: f64, b: f64, rel: f64) -> bool {
    (a - b).abs() <= rel * b.abs()
}

#[test]
fn zams_sun_matches_tout_1996() {
    let z = zams(1.0, 0.02);
    assert!(close(z.luminosity, 0.698, 0.01), "L = {}", z.luminosity);
    assert!(close(z.radius, 0.888, 0.01), "R = {}", z.radius);
    assert!(close(z.t_ms, 11_000.0, 0.05), "tMS = {}", z.t_ms);
}

#[test]
fn zams_is_monotonic_in_mass() {
    let mut last = 0.0;
    for m in [0.1, 0.3, 0.6, 1.0, 2.0, 5.0, 10.0, 30.0, 100.0] {
        let l = zams(m, 0.02).luminosity;
        assert!(l > last, "L not increasing at {m}");
        last = l;
    }
}

#[test]
fn sun_becomes_a_carbon_oxygen_white_dwarf() {
    let t = evolve(1.0, &Options::default());
    assert_eq!(t.fate(), Phase::CarbonOxygenWhiteDwarf);
    let m = t.final_sample().mass;
    assert!((0.48..0.62).contains(&m), "WD mass {m}");
    let codes: Vec<i32> = t.phases().iter().map(|p| p.kw).collect();
    assert_eq!(codes, vec![1, 2, 3, 4, 5, 6, 11]);
    let tip = t.samples.iter().filter(|s| s.kw == 3).map(|s| s.radius).fold(0.0, f64::max);
    assert!(tip > 100.0, "red giant tip radius {tip}");
}

#[test]
fn massive_stars_collapse() {
    assert_eq!(evolve(15.0, &Options::default()).fate(), Phase::NeutronStar);
    assert_eq!(evolve(40.0, &Options::default()).fate(), Phase::BlackHole);
    let ns = evolve(12.0, &Options::default()).final_sample().mass;
    assert!((1.1..2.5).contains(&ns), "NS mass {ns}");
}

#[test]
fn intermediate_masses_leave_white_dwarfs() {
    for m in [2.0, 4.0, 6.0] {
        let f = evolve(m, &Options::default()).fate();
        assert!(matches!(f, Phase::CarbonOxygenWhiteDwarf | Phase::OxygenNeonWhiteDwarf), "{m}: {f:?}");
    }
}

#[test]
fn low_metallicity_stars_live_faster_and_hotter() {
    let a = zams(1.0, 0.02);
    let b = zams(1.0, 0.001);
    assert!(b.teff > a.teff);
    assert!(b.t_ms < a.t_ms);
}

#[test]
fn time_always_increases_and_mass_never_grows() {
    for m in [0.7, 1.0, 3.0, 8.0, 20.0, 60.0] {
        let t = evolve(m, &Options::default());
        for w in t.samples.windows(2) {
            assert!(w[1].t >= w[0].t, "{m}: time went backwards");
            if w[1].kw < 10 && w[0].kw < 10 {
                assert!(w[1].mass <= w[0].mass + 1e-9, "{m}: mass grew");
            }
            assert!(w[1].radius.is_finite() && w[1].luminosity.is_finite());
        }
    }
}

#[test]
fn no_winds_keeps_the_mass() {
    let o = Options { neta: 0.0, t_end: Some(11_500.0), ..Default::default() };
    let t = evolve(1.0, &o);
    assert!(close(t.final_sample().mass, 1.0, 1e-3));
}

#[test]
fn stop_time_is_respected() {
    let o = Options { t_end: Some(4_600.0), ..Default::default() };
    let t = evolve(1.0, &o);
    let s = t.final_sample();
    assert!(close(s.t, 4_600.0, 1e-6));
    assert_eq!(s.kw, 1);
    // The present-day Sun: brighter and larger than on the ZAMS, close to 1 L☉ / 1 R☉.
    assert!((0.85..1.2).contains(&s.luminosity), "L(4.6 Gyr) = {}", s.luminosity);
    assert!((0.9..1.1).contains(&s.radius), "R(4.6 Gyr) = {}", s.radius);
}

#[test]
fn lane_emden_known_values() {
    let p1 = lane_emden(1.0, 1e-4);
    assert!(close(p1.xi1, std::f64::consts::PI, 1e-4));
    let p3 = lane_emden(3.0, 1e-4);
    assert!(close(p3.xi1, 6.89685, 1e-4), "{}", p3.xi1);
    assert!(close(p3.density_contrast, 54.18, 2e-3), "{}", p3.density_contrast);
    let p15 = lane_emden(1.5, 1e-4);
    assert!(close(p15.xi1, 3.65375, 1e-4));
}

#[test]
fn eddington_model_of_the_sun() {
    let p = interior(1.0, 1.0, 0.7, 0.02, 3.0, 400);
    assert!((1.0e7..2.5e7).contains(&p.central_temperature), "Tc = {}", p.central_temperature);
    assert!((60.0..120.0).contains(&p.central_density), "ρc = {}", p.central_density);
    assert!(p.beta > 0.99);
    assert!(p.m.windows(2).all(|w| w[1] >= w[0] - 1e-12));
}

#[test]
fn spectral_types() {
    assert_eq!(spectral_type(5772.0), "G2");
    assert_eq!(&spectral_type(30000.0)[..1], "B");
    assert_eq!(&spectral_type(3300.0)[..1], "M");
}

#[test]
fn resample_keeps_phase_boundaries() {
    let t = evolve(1.0, &Options::default());
    let r = t.resample(80);
    assert!(r.samples.len() <= 120);
    assert_eq!(r.events.len(), t.events.len());
    for e in &r.events {
        assert_eq!(r.samples[e.index].kw, e.to);
    }
}

#[test]
fn renderer_draws_every_body_without_hard_edges() {
    use cosmicstudio::render::{render, sky, Body, Layer, Scene};
    for body in [Body::Star, Body::WhiteDwarf, Body::NeutronStar, Body::BlackHole, Body::Nothing] {
        for (nebula, nova) in [(-1.0, -1.0), (0.9, -1.0), (-1.0, 0.9)] {
            let s = Scene { body, nebula, nova, radius: if body == Body::Star { 60.0 } else { 6.0 }, ..Default::default() };
            let img = render(&s);
            assert_eq!(img.len(), 256 * 256 * 4);
            // The corners are empty, so the square picture never shows on the sky.
            assert!(img[3] <= 2, "{body:?} {nebula} {nova}: corner alpha {}", img[3]);
            for px in img.chunks(4) {
                assert!(px[0] <= px[3] && px[1] <= px[3] && px[2] <= px[3], "not premultiplied");
            }
        }
    }
    let star = render(&Scene::default());
    let at = |v: &[u8], x: usize, y: usize| v[(y * 256 + x) * 4 + 3];
    assert_eq!(at(&star, 128, 128), 255);
    let layers = vec![Layer { outer: 1.0, rgb: [0.9, 0.3, 0.1], convective: true }, Layer { outer: 0.3, rgb: [1.0, 1.0, 0.9], convective: false }];
    assert_ne!(render(&Scene { layers, ..Default::default() }), star);
    assert_eq!(sky(33, 21, 1).len(), 33 * 21 * 4);
}
