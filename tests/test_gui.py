import os
import re
import time
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

import cosmicstudio as cs  # noqa: E402


@pytest.fixture(scope="module")
def app():
    from PySide6.QtCore import QStandardPaths

    from cosmicstudio.gui import app as A

    QStandardPaths.setTestModeEnabled(True)
    qa = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    A.prepare(qa)
    return qa


@pytest.fixture
def window(app):
    from cosmicstudio.gui.app import MainWindow

    w = MainWindow(1.0, lang="en", mode=0)
    w.show()
    app.processEvents()
    yield w
    w.close()


def test_every_view_draws(app, window):
    w = window
    for mode in (0, 1):
        w.set_mode(mode)
        for cut in (False, True):
            w.set_cut(cut)
            for tab in range(4):
                w.set_tab(tab)
                for f in (0.0, 0.5, 1.0):
                    w.seek(f * (len(w.track.samples) - 1))
                    w.stage.render_now(200)
                    assert not w.grab().isNull()


def test_language_switch_keeps_the_moment(app, window):
    w = window
    w.seek(700)
    w.pin_current()
    w.set_language("tr")
    assert w.pos == 700 and len(w.pinned) == 1
    assert w.name.text() == "Kırmızı dev"
    w.set_language("en")
    assert w.name.text() == "Red giant"


def test_famous_stars_open_as_they_look_today(window):
    for key, teff, radius in [("sun", 5772, 1.0), ("betelgeuse", 3600, 764), ("rigel", 12100, 79), ("arcturus", 4290, 25)]:
        window.load_preset(cs.preset(key))
        s = window.current()
        assert s.teff == pytest.approx(teff, rel=0.15), key
        assert s.radius == pytest.approx(radius, rel=0.25), key


def test_playing_never_skips_a_milestone(window):
    w = window
    w.set_mass(15.0)
    w._rebuild(reset=True)
    w._set_playing(True)
    seen = {w.current().kw}
    for _ in range(4000):
        w.hold = 0.0
        w._advance(0.3)
        seen.add(w.current().kw)
        if not w.playing:
            break
    assert not w.playing
    assert seen == {p.kw for p in w.track.phases}


def test_supernova_holds_and_bursts(window):
    w = window
    w.start_tour("A supernova", 15.0)
    e = next(e for e in w.track.events if e.to_kw == 13)
    w.pos, w.hold = e.index - 0.01, 0.0
    w._advance(1.0)
    assert w.pos == e.index and w.hold > time.monotonic()
    nebula, nova, gas = w.stage._gas()
    assert nebula < 0 <= nova < 0.5 and gas > 0
    w.end_tour()
    assert not w.playing


def test_ribbon_maps_back_and_forth(window):
    r = window.ribbon
    for on in (False, True):
        r.set_true_time(on)
        assert r._shown[0] == 0 and r._shown[-1] == pytest.approx(1)
        assert all(b >= a for a, b in zip(r._shown, r._shown[1:]))
    for i in (0, 10, 400, len(r._story) - 1):
        assert r.index_at_story(r.story_of(i)) == pytest.approx(i, abs=1.01)


def test_everything_on_screen_has_turkish():
    from cosmicstudio.gui import i18n

    src = "\n".join(p.read_text(encoding="utf-8") for p in Path(i18n.__file__).parent.glob("*.py") if p.name != "i18n.py")
    used = set(re.findall(r'\btr\(\s*"([^"\\]+)"', src)) | set(re.findall(r'\badd\("([^"]+)"', src))
    used |= set(re.findall(r'(?:Shell\([^"\n]*|, )"((?:[a-z]+[ -])+(?:zone|core|envelope|shell|layer|star))"', src))
    for mass in (0.2, 1, 5, 8, 15, 40):
        used |= {e.label for e in cs.evolve(mass).events}
    used |= {p.name for p in cs.presets()} - {"Proxima Centauri", "Arcturus", "Vega", "Antares", "Betelgeuse", "Rigel"}
    missing = sorted(u for u in used if u not in i18n.TR)
    assert not missing
    assert all(len(i18n.STORY[x]) == 16 for x in i18n.LANGS) and len(i18n.DESC_TR) == 16


def test_numbers_follow_the_language():
    from cosmicstudio.gui import i18n

    i18n.set_lang("tr")
    assert i18n.num(1.25) == "1,25" and i18n.age(4600) == "4,6 milyar yaşında"
    i18n.set_lang("en")
    assert i18n.num(1.25) == "1.25" and i18n.age(4600) == "4.6 billion years old"
    assert i18n.rich("2 × 10⁻⁷ M☉") == "2 × 10<sup>−7</sup> M☉"
