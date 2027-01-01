//! WebAssembly bindings. Every function returns a JSON string that the
//! JavaScript wrapper (`npm/index.js`) parses into plain objects.
use wasm_bindgen::prelude::*;

fn js<T: serde::Serialize>(v: &T) -> String {
    serde_json::to_string(v).unwrap_or_else(|e| format!("{{\"error\":\"{e}\"}}"))
}

#[wasm_bindgen(js_name = evolveJson)]
pub fn evolve_json(mass: f64, z: f64, t_end: f64, remnant_time: f64, neta: f64, points: u32) -> String {
    let o = cosmicstudio::Options {
        z,
        t_end: if t_end > 0.0 { Some(t_end) } else { None },
        remnant_time,
        neta,
        ..Default::default()
    };
    let mut t = cosmicstudio::evolve(mass, &o);
    if points > 0 {
        t = t.resample(points as usize);
    }
    let phases = t.phases();
    js(&serde_json::json!({"track": t, "phases": phases}))
}

#[wasm_bindgen(js_name = zamsJson)]
pub fn zams_json(mass: f64, z: f64) -> String {
    js(&cosmicstudio::zams(mass, z))
}

#[wasm_bindgen(js_name = interiorJson)]
pub fn interior_json(mass: f64, radius: f64, x: f64, z: f64, n: f64, points: u32) -> String {
    js(&cosmicstudio::interior(mass, radius, x, z, n, points as usize))
}

#[wasm_bindgen(js_name = polytropeJson)]
pub fn polytrope_json(n: f64) -> String {
    js(&cosmicstudio::lane_emden(n, 1e-3))
}

#[wasm_bindgen(js_name = presetsJson)]
pub fn presets_json() -> String {
    js(&cosmicstudio::PRESETS)
}

#[wasm_bindgen(js_name = phasesJson)]
pub fn phases_json() -> String {
    let v: Vec<_> = cosmicstudio::Phase::ALL
        .iter()
        .map(|p| serde_json::json!({"kw": p.kw(), "code": p.code(), "name": p.name(), "nameTr": p.name_tr(), "color": p.color(), "description": p.description()}))
        .collect();
    js(&v)
}

#[wasm_bindgen(js_name = spectralType)]
pub fn spectral_type(teff: f64) -> String {
    cosmicstudio::spectral_type(teff)
}

#[wasm_bindgen]
pub fn version() -> String {
    cosmicstudio::VERSION.to_string()
}
