//! Python bindings (`cosmicstudio._core`). Results cross the boundary as JSON
//! so the Python side stays a thin, dependency-free wrapper.
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyBytes;

fn js<T: serde::Serialize>(v: &T) -> PyResult<String> {
    serde_json::to_string(v).map_err(|e| PyValueError::new_err(e.to_string()))
}

#[pyfunction]
#[pyo3(signature = (mass, z=0.02, t_end=None, remnant_time=2000.0, neta=0.5, points=0))]
fn evolve_json(mass: f64, z: f64, t_end: Option<f64>, remnant_time: f64, neta: f64, points: usize) -> PyResult<String> {
    if !(0.08..=150.0).contains(&mass) {
        return Err(PyValueError::new_err("mass must be between 0.08 and 150 solar masses"));
    }
    let o = cosmicstudio::Options { z, t_end, remnant_time, neta, ..Default::default() };
    let mut t = cosmicstudio::evolve(mass, &o);
    if points > 0 {
        t = t.resample(points);
    }
    let phases = t.phases();
    js(&serde_json::json!({"track": t, "phases": phases}))
}

#[pyfunction]
#[pyo3(signature = (mass, z=0.02))]
fn zams_json(mass: f64, z: f64) -> PyResult<String> {
    js(&cosmicstudio::zams(mass, z))
}

#[pyfunction]
#[pyo3(signature = (mass, radius, x=0.7, z=0.02, n=3.0, points=200))]
fn interior_json(mass: f64, radius: f64, x: f64, z: f64, n: f64, points: usize) -> PyResult<String> {
    js(&cosmicstudio::interior(mass, radius, x, z, n, points))
}

#[pyfunction]
#[pyo3(signature = (n, h=1e-3))]
fn polytrope_json(n: f64, h: f64) -> PyResult<String> {
    js(&cosmicstudio::lane_emden(n, h))
}

#[pyfunction]
fn presets_json() -> PyResult<String> {
    js(&cosmicstudio::PRESETS)
}

#[pyfunction]
fn phases_json() -> PyResult<String> {
    let v: Vec<_> = cosmicstudio::Phase::ALL
        .iter()
        .map(|p| serde_json::json!({"kw": p.kw(), "code": p.code(), "name": p.name(), "name_tr": p.name_tr(), "color": p.color(), "description": p.description()}))
        .collect();
    js(&v)
}

#[pyfunction]
fn spectral_type(teff: f64) -> String {
    cosmicstudio::spectral_type(teff)
}

/// Draw a star portrait; returns premultiplied BGRA bytes.
/// `layers` is a flat list of (outer, r, g, b, convective) tuples from the surface inwards.
#[pyfunction]
#[pyo3(signature = (width, height, cx, cy, radius, body, teff, cells, contrast, spots, time, layers, nebula=-1.0, nova=-1.0, gas=1.0))]
#[allow(clippy::too_many_arguments)]
fn render<'py>(
    py: Python<'py>, width: usize, height: usize, cx: f32, cy: f32, radius: f32, body: u8, teff: f32, cells: f32,
    contrast: f32, spots: f32, time: f32, layers: Vec<(f32, f32, f32, f32, bool)>, nebula: f32, nova: f32, gas: f32,
) -> Bound<'py, PyBytes> {
    use cosmicstudio::render::{Body, Layer, Scene};
    let scene = Scene {
        width, height, cx, cy, radius: radius.max(0.5), teff, cells, contrast, spots, time, nebula, nova, gas,
        body: match body { 0 => Body::Star, 1 => Body::WhiteDwarf, 2 => Body::NeutronStar, 3 => Body::BlackHole, _ => Body::Nothing },
        layers: layers.into_iter().map(|(outer, r, g, b, convective)| Layer { outer, rgb: [r, g, b], convective }).collect(),
    };
    let v = py.allow_threads(|| cosmicstudio::render::render(&scene));
    PyBytes::new(py, &v)
}

/// Star-field background; returns opaque BGRA bytes.
#[pyfunction]
fn sky(py: Python<'_>, width: usize, height: usize, seed: u32) -> Bound<'_, PyBytes> {
    let v = py.allow_threads(|| cosmicstudio::render::sky(width, height, seed));
    PyBytes::new(py, &v)
}

#[pymodule]
fn _core(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(evolve_json, m)?)?;
    m.add_function(wrap_pyfunction!(zams_json, m)?)?;
    m.add_function(wrap_pyfunction!(interior_json, m)?)?;
    m.add_function(wrap_pyfunction!(polytrope_json, m)?)?;
    m.add_function(wrap_pyfunction!(presets_json, m)?)?;
    m.add_function(wrap_pyfunction!(phases_json, m)?)?;
    m.add_function(wrap_pyfunction!(spectral_type, m)?)?;
    m.add_function(wrap_pyfunction!(render, m)?)?;
    m.add_function(wrap_pyfunction!(sky, m)?)?;
    m.add("CORE_VERSION", cosmicstudio::VERSION)?;
    Ok(())
}
