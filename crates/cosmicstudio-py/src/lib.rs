//! Python bindings (`cosmicstudio._core`). Results cross the boundary as JSON
//! so the Python side stays a thin, dependency-free wrapper.
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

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

#[pymodule]
fn _core(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(evolve_json, m)?)?;
    m.add_function(wrap_pyfunction!(zams_json, m)?)?;
    m.add_function(wrap_pyfunction!(interior_json, m)?)?;
    m.add_function(wrap_pyfunction!(polytrope_json, m)?)?;
    m.add_function(wrap_pyfunction!(presets_json, m)?)?;
    m.add_function(wrap_pyfunction!(phases_json, m)?)?;
    m.add_function(wrap_pyfunction!(spectral_type, m)?)?;
    m.add("CORE_VERSION", cosmicstudio::VERSION)?;
    Ok(())
}
