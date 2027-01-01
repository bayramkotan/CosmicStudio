import json
import math

import pytest

import cosmicstudio as cs
from cosmicstudio import cli


def test_sun_lifecycle():
    sun = cs.evolve(1.0)
    assert sun.fate.code == "COWD"
    assert 10_000 < sun.main_sequence_lifetime < 12_000
    assert 0.48 < sun.final.mass < 0.62
    assert [p.code for p in sun.phases] == ["MS", "HG", "GB", "CHeB", "EAGB", "TPAGB", "COWD"]


def test_present_day_sun():
    s = cs.evolve(1.0).at(4600.0)
    assert s.kw == 1
    assert 0.85 < s.luminosity < 1.2
    assert 0.9 < s.radius < 1.1
    assert s.spectral_type.startswith("G")


@pytest.mark.parametrize("mass,fate", [(0.8, {"HeWD", "COWD"}), (3, {"COWD"}), (15, {"NS"}), (40, {"BH"})])
def test_fates(mass, fate):
    assert cs.evolve(mass).fate.code in fate


def test_columns_and_exports(tmp_path):
    t = cs.evolve(2.0, points=80)
    cols = t.columns()
    assert len(cols["luminosity"]) == len(t)
    csv_path = tmp_path / "t.csv"
    t.to_csv(str(csv_path))
    assert csv_path.read_text().startswith("t,kw,mass")
    d = json.loads(t.to_json())
    assert d["initial_mass"] == pytest.approx(2.0)


def test_zams_and_interior():
    z = cs.zams(1.0)
    assert z.luminosity == pytest.approx(0.698, rel=0.01)
    p = cs.interior(1.0, 1.0)
    assert 1e7 < p.central_temperature < 2.5e7
    assert all(b >= a - 1e-12 for a, b in zip(p.m, p.m[1:]))
    assert cs.polytrope(1.0)["xi1"] == pytest.approx(math.pi, rel=1e-3)


def test_presets_and_phase_info():
    assert cs.preset("betelgeuse").mass > 10
    with pytest.raises(KeyError):
        cs.preset("nope")
    assert cs.phase_info(14).name == "Black hole"
    assert cs.phase_info(11).is_remnant


def test_validation():
    with pytest.raises(ValueError):
        cs.evolve(500)


@pytest.mark.parametrize("argv", [["fate", "1", "20"], ["evolve", "sun", "-n", "20"], ["zams", "1", "5"],
                                  ["phases", "5"], ["interior", "1"], ["polytrope", "3"], ["presets"], ["types"],
                                  ["evolve", "2", "-f", "json"], ["fate", "1", "-f", "csv"]])
def test_cli(argv, capsys):
    assert cli.main(argv) == 0
    assert capsys.readouterr().out
