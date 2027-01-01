import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture(scope="module")
def app():
    from cosmicstudio.gui import app as A

    qa = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    qa.setStyleSheet(A.T.stylesheet())
    return qa


def test_window_plays_through_a_life(app):
    import cosmicstudio as cs
    from cosmicstudio.gui.app import MainWindow

    w = MainWindow(1.0, 0.02)
    w.resize(1400, 860)
    w.show()
    n = len(w.track.samples)
    for tab in range(4):
        w.tabs.setCurrentIndex(tab)
        for f in (0.0, 0.3, 0.6, 0.9, 1.0):
            w.seek(f * (n - 1))
            app.processEvents()
            assert not w.grab().isNull()
    w.pin_current()
    w.load_preset(cs.preset("betelgeuse"))
    w.jump_phase(1)
    w.seek(len(w.track.samples) - 1)
    app.processEvents()
    assert w.track.fate.code in {"NS", "BH"}
    w.hr.set_whole_life(True)
    w.toggle_play()
    for _ in range(5):
        w._advance()
    w.close()
