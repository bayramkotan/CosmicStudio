"""CosmicStudio desktop application."""
from __future__ import annotations

import math
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from PySide6.QtCore import QEvent, QLocale, QPoint, QSettings, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QIcon, QKeySequence, QPalette, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QComboBox, QDoubleSpinBox, QFileDialog, QGridLayout,
                               QHBoxLayout, QHeaderView, QLabel, QMainWindow, QMenu, QMessageBox, QScrollArea,
                               QStackedWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

import cosmicstudio as cs

from . import i18n
from . import theme as T
from .charts import History, ProfileChart
from .hr import HRDiagram
from .i18n import fixed, num, rich, tr
from .ribbon import Ribbon
from .stage import NOVA_SECONDS, Stage, shells
from .util import blackbody, mass_to_slider, slider_to_mass
from .widgets import IconButton, LightSlider, Segmented, StarItem, Swatch, TextButton, label

ICON = Path(__file__).parent.parent / "assets" / "icon.png"
LIFE_SECONDS = 55.0  # a whole life at normal speed
SPEEDS = [0.25, 0.5, 1.0, 2.0, 4.0]
Z_CHOICES = [0.0001, 0.001, 0.004, 0.008, 0.02, 0.03]
TOURS = [("The Sun's future", 1.0), ("A supernova", 15.0), ("Birth of a black hole", 40.0), ("The most patient star", 0.2)]
# Present-day surface temperature (K) and radius (R☉) of the famous stars, rounded from the literature.
TODAY = {"proxima": (2990, 0.154), "sun": (5772, 1.0), "alphacena": (5790, 1.22), "arcturus": (4290, 25.4), "sirius": (9940, 1.71),
         "vega": (9600, 2.5), "spica": (25300, 7.5), "antares": (3660, 680), "betelgeuse": (3600, 764), "rigel": (12100, 79),
         "etacar": (9400, 240)}
PLANETS = [(83.3, "Mercury"), (155.6, "Venus"), (215.0, "Earth"), (327.6, "Mars"), (1118.9, "Jupiter")]


class MainWindow(QMainWindow):
    def __init__(self, mass: float = 1.0, z: float = 0.02, lang: Optional[str] = None, mode: Optional[int] = None):
        super().__init__()
        self.cfg = QSettings("Kotan Tech", "CosmicStudio")
        i18n.set_lang(lang or i18n.detect())
        self.mode = int(self.cfg.value("mode", 0)) if mode is None else mode
        self.mass, self.z, self.eta = mass, z, 0.5
        self.track: Optional[cs.Track] = None
        self.pos = 0.0
        self.speed = 1.0
        self.playing = False
        self.tour: Optional[str] = None
        self.hold = 0.0  # wall-clock moment until which playback waits
        self.cut = False
        self.true_time = False
        self.tab = 0
        self.still = str(self.cfg.value("still", "false")).lower() == "true"
        self.pinned: List[Tuple[cs.Track, str]] = []
        self._last = time.monotonic()
        self.stage: Optional[Stage] = None

        self.setWindowTitle("CosmicStudio")
        self.setWindowIcon(QIcon(str(ICON)))
        self.setMinimumSize(1060, 680)
        self.resize(1440, 880)
        self._recompute = QTimer(self, singleShot=True, interval=40)
        self._recompute.timeout.connect(self._rebuild)
        self._clock = QTimer(self, interval=33)
        self._clock.timeout.connect(self._advance)
        self._keys()
        self._build()
        self._rebuild(reset=True)

    # ================================================================== building
    def _build(self) -> None:
        """(Re)create every widget; used again when the language changes."""
        if self.stage is not None:
            self.stage.stop()
        st = self.stage = Stage()
        st.still, st.cut = self.still, self.cut
        self.setCentralWidget(st)
        st.installEventFilter(self)
        st.setFocus()
        self.top = self._top_bar(st)
        self.story = self._story_panel(st)
        self.chooser = self._chooser(st)
        self.values = self._values_panel(st)
        self.data = self._data_panel(st)
        self.deck = self._deck(st)
        self.legend = QWidget(st)
        self.legend_box = QVBoxLayout(self.legend)
        self.legend_box.setContentsMargins(0, 0, 0, 0)
        self.legend_box.setSpacing(3)
        self._legend_key = None
        self.caption = label("", 9.5, name="third")
        self.caption.setParent(st)
        self.caption.setAlignment(Qt.AlignCenter)
        self.toast = label("", 10.5, 500)
        self.toast.setParent(st)
        self.toast.setStyleSheet(f"background: {T.RAISED}; border: 1px solid {T.LINE}; border-radius: 4px; padding: 9px 16px;")
        self.toast.hide()
        self._apply_mode()

    def _top_bar(self, parent) -> QWidget:
        bar = QWidget(parent)
        h = QHBoxLayout(bar)
        h.setContentsMargins(28, 0, 22, 0)
        h.setSpacing(10)
        h.addWidget(label("CosmicStudio", 13, display=True))
        h.addSpacing(18)
        self.mode_pick = Segmented([tr("Simple"), tr("Advanced")], self.mode)
        self.mode_pick.changed.connect(self.set_mode)
        h.addWidget(self.mode_pick)
        h.addStretch(1)
        self.cut_btn = TextButton(tr("Look inside"), checkable=True)
        self.cut_btn.setChecked(self.cut)
        self.cut_btn.toggled.connect(self.set_cut)
        h.addWidget(self.cut_btn)
        self.lang_pick = Segmented(["English", "Türkçe"], i18n.LANGS.index(i18n.lang()))
        self.lang_pick.changed.connect(lambda i: QTimer.singleShot(0, lambda: self.set_language(i18n.LANGS[i])))
        h.addWidget(self.lang_pick)
        menu = TextButton(tr("Menu"))
        menu.clicked.connect(lambda: self._menu().exec(menu.mapToGlobal(QPoint(0, menu.height() + 4))))
        h.addWidget(menu)
        return bar

    def _story_panel(self, parent) -> QWidget:
        w = QWidget(parent)
        v = QVBoxLayout(w)
        v.setContentsMargins(28, 10, 0, 0)
        v.setSpacing(6)
        self.tour_label = label("", 10.5, 600)
        v.addWidget(self.tour_label)
        self.name = label("", 24, display=True, wrap=True)
        v.addWidget(self.name)
        self.age = label("", 13.5, 500, "second")
        v.addWidget(self.age)
        v.addSpacing(8)
        self.text = label("", 12, wrap=True)
        v.addWidget(self.text)
        v.addSpacing(16)
        g = QGridLayout()
        g.setHorizontalSpacing(18)
        g.setVerticalSpacing(7)
        self.facts: Dict[str, QLabel] = {}
        for i, k in enumerate(["Width", "Brightness", "Surface", "Mass"]):
            g.addWidget(label(tr(k), 11, name="third"), i, 0, Qt.AlignTop)
            self.facts[k] = label("", 11, 500, wrap=True)
            g.addWidget(self.facts[k], i, 1)
        g.setColumnStretch(1, 1)
        v.addLayout(g)
        v.addSpacing(8)
        self.swallow = label("", 11, name="second", wrap=True)
        v.addWidget(self.swallow)
        v.addSpacing(8)
        row = QHBoxLayout()
        self.go_on = TextButton(tr("Continue"), solid=True)
        self.go_on.clicked.connect(self._continue)
        self.stop_tour = TextButton(tr("End tour"))
        self.stop_tour.clicked.connect(self.end_tour)
        row.addWidget(self.go_on)
        row.addWidget(self.stop_tour)
        row.addStretch(1)
        v.addLayout(row)
        v.addStretch(1)
        return w

    def _chooser(self, parent) -> QWidget:
        scroll = QScrollArea(parent)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.viewport().setAutoFillBackground(False)
        w = QWidget()
        scroll.setWidget(w)
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 10, 24, 0)
        v.setSpacing(1)
        v.addWidget(label(tr("Mass at birth"), 11, 600))
        self.mass_text = label("", 17, display=True)
        v.addWidget(self.mass_text)
        self.mass_slider = LightSlider(mass_to_slider(self.mass), [(0, num(0.1)), (1 / 3, "1"), (2 / 3, "10"), (1, "100")],
                                       tr("Mass at birth"))
        self.mass_slider.moved.connect(lambda x: self.set_mass(slider_to_mass(x)))
        v.addWidget(self.mass_slider)
        self.fate = label("", 11, name="second", wrap=True)
        v.addWidget(self.fate)
        v.addSpacing(16)
        v.addWidget(label(tr("Known stars"), 11, 600))
        v.addSpacing(3)
        self.items: List[Tuple[cs.Preset, StarItem]] = []
        for pr in cs.presets():
            it = StarItem(tr(pr.name), *TODAY[pr.key], f"{num(pr.mass)} {tr('times the Sun')}")
            it.clicked.connect(lambda _=False, pr=pr: self.load_preset(pr))
            self.items.append((pr, it))
            v.addWidget(it)
        v.addSpacing(16)
        v.addWidget(label(tr("Guided tours"), 11, 600))
        v.addSpacing(3)
        for name, mass in TOURS:
            b = TextButton(tr(name), size=11)
            b.clicked.connect(lambda _=False, n=name, m=mass: self.start_tour(n, m))
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.addWidget(b)
            row.addStretch(1)
            v.addLayout(row)
        v.addStretch(1)
        return scroll

    def _values_panel(self, parent) -> QWidget:
        scroll = QScrollArea(parent)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.viewport().setAutoFillBackground(False)
        w = QWidget()
        scroll.setWidget(w)
        v = QVBoxLayout(w)
        v.setContentsMargins(28, 10, 10, 0)
        v.setSpacing(5)
        self.pro_name = label("", 15, display=True, wrap=True)
        v.addWidget(self.pro_name)
        self.pro_text = label("", 10.5, name="second", wrap=True)
        v.addWidget(self.pro_text)
        v.addSpacing(8)
        g = QGridLayout()
        g.setVerticalSpacing(4)
        self.v: Dict[str, QLabel] = {}
        for i, k in enumerate(["Age", "Mass", "Core mass", "Luminosity", "Radius", "Surface temperature", "Spectral type",
                               "Surface gravity", "Wind", "Convective envelope"]):
            g.addWidget(label(tr(k), 10.5, name="third"), i, 0)
            self.v[k] = label("", 10.5, 600)
            self.v[k].setTextInteractionFlags(Qt.TextSelectableByMouse)
            g.addWidget(self.v[k], i, 1, Qt.AlignRight)
        v.addLayout(g)
        v.addSpacing(14)
        self.star_box = QComboBox()
        self.star_box.addItem(tr("Choose a star"))
        for pr in cs.presets():
            self.star_box.addItem(tr(pr.name))
        self.star_box.activated.connect(lambda i: self.load_preset(cs.presets()[i - 1]) if i else None)
        v.addWidget(self.star_box)
        c = QGridLayout()
        c.setVerticalSpacing(6)
        self.mass_box = QDoubleSpinBox()
        self.mass_box.setLocale(QLocale(QLocale.Turkish if i18n.lang() == "tr" else QLocale.English))
        self.mass_box.setRange(0.1, 150.0)
        self.mass_box.setDecimals(2)
        self.mass_box.setSingleStep(0.1)
        self.mass_box.setSuffix(" M☉")
        self.mass_box.setKeyboardTracking(False)
        self.mass_box.valueChanged.connect(self.set_mass)
        self.z_box = QComboBox()
        self.z_box.addItems([fixed(z, 4).rstrip("0") for z in Z_CHOICES])
        self.z_box.activated.connect(lambda i: self.set_z(Z_CHOICES[i]))
        self.eta_slider = LightSlider(self.eta / 3, name=tr("Wind strength η"))
        self.eta_slider.moved.connect(self._set_eta)
        self.eta_text = label(num(self.eta), 10.5, 600)
        for i, (k, wid) in enumerate([("Mass at birth", self.mass_box), ("Metallicity Z", self.z_box)]):
            c.addWidget(label(tr(k), 10.5, name="third"), i, 0)
            c.addWidget(wid, i, 1)
        c.addWidget(label(tr("Wind strength η"), 10.5, name="third"), 2, 0)
        c.addWidget(self.eta_text, 2, 1, Qt.AlignRight)
        c.addWidget(self.eta_slider, 3, 0, 1, 2)
        v.addLayout(c)
        keep = TextButton(tr("Keep for comparison"))
        keep.clicked.connect(self.pin_current)
        row = QHBoxLayout()
        row.addWidget(keep)
        row.addStretch(1)
        v.addLayout(row)
        self.pin_box = QVBoxLayout()
        self.pin_box.setSpacing(0)
        v.addLayout(self.pin_box)
        v.addStretch(1)
        self._render_pinned()
        return scroll

    def _data_panel(self, parent) -> QWidget:
        w = QWidget(parent)
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 8, 26, 0)
        v.setSpacing(10)
        head = QHBoxLayout()
        self.tab_pick = Segmented([tr("H–R diagram"), tr("Over time"), tr("Interior"), tr("Phases")], self.tab)
        self.tab_pick.changed.connect(self.set_tab)
        head.addWidget(self.tab_pick)
        head.addStretch(1)
        self.whole = TextButton(tr("Whole life"), checkable=True)
        head.addWidget(self.whole)
        v.addLayout(head)
        self.pages = QStackedWidget()
        self.hr = HRDiagram()
        self.hr.setToolTip("")
        self.hr.scrubbed.connect(lambda i: self.seek(float(i)))
        self.whole.toggled.connect(self.hr.set_whole_life)
        page = QWidget()
        pv = QVBoxLayout(page)
        pv.setContentsMargins(0, 0, 0, 0)
        pv.addWidget(self.hr, 1)
        pv.addWidget(label(tr("Zoom with the wheel, double-click to reset"), 9.5, name="third"))
        self.pages.addWidget(page)
        self.history = History()
        self.history.scrubbed.connect(self.seek)
        self.pages.addWidget(self.history)
        page = QWidget()
        pv = QVBoxLayout(page)
        pv.setContentsMargins(0, 0, 0, 0)
        self.profile = ProfileChart()
        pv.addWidget(self.profile, 1)
        pv.addWidget(label(tr("each curve relative to its maximum"), 9.5, name="third"))
        g = QGridLayout()
        self.c: Dict[str, QLabel] = {}
        for i, k in enumerate(["Central temperature", "Central density", "Central pressure", "Gas pressure share", "Fusion luminosity"]):
            g.addWidget(label(tr(k), 10.5, name="third"), i, 0)
            self.c[k] = label("", 10.5, 600)
            g.addWidget(self.c[k], i, 1, Qt.AlignRight)
        pv.addLayout(g)
        self.profile_note = label("", 9.5, name="third", wrap=True)
        pv.addWidget(self.profile_note)
        self.pages.addWidget(page)
        self.table = QTableWidget(0, 3)
        self.table.setFont(T.font(10.5))
        self.table.setHorizontalHeaderLabels([tr("Phase"), tr("Starts"), tr("Lasts")])
        self.table.horizontalHeader().setFont(T.font(10))
        self.table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table.horizontalHeader().setFixedHeight(34)
        self.table.verticalHeader().hide()
        self.table.setShowGrid(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.cellClicked.connect(lambda r, _c: self.seek(float(self.track.phases[r].start_index)))
        self.pages.addWidget(self.table)
        v.addWidget(self.pages, 1)
        return w

    def _deck(self, parent) -> QWidget:
        w = QWidget(parent)
        h = QHBoxLayout(w)
        h.setContentsMargins(24, 0, 24, 10)
        h.setSpacing(4)
        self.play_btn = IconButton("play", tr("Play"), 56)
        self.play_btn.clicked.connect(self.toggle_play)
        h.addWidget(self.play_btn)
        for kind, tip, fn in [("restart", "Back to birth", lambda: self.seek(0.0)), ("prev", "Previous phase", lambda: self.jump(-1)),
                              ("next", "Next phase", lambda: self.jump(1))]:
            b = IconButton(kind, tr(tip))
            b.clicked.connect(fn)
            h.addWidget(b)
        self.ribbon = Ribbon()
        self.ribbon.true_time = self.true_time
        self.ribbon.scrubbed.connect(self.seek)
        h.addSpacing(8)
        h.addWidget(self.ribbon, 1)
        h.addSpacing(6)
        side = QVBoxLayout()
        side.setSpacing(2)
        side.addStretch(1)
        self.speed_btn = TextButton("")
        self.speed_btn.setToolTip(tr("Speed"))
        self.speed_btn.clicked.connect(self._next_speed)
        side.addWidget(self.speed_btn)
        self.scale_btn = TextButton(tr("True time scale"), size=10, checkable=True)
        self.scale_btn.setChecked(self.true_time)
        self.scale_btn.toggled.connect(self._set_true_time)
        side.addWidget(self.scale_btn)
        side.addStretch(1)
        h.addLayout(side)
        self._speed_text()
        return w

    def _keys(self) -> None:
        for key, fn in [("Space", self.toggle_play), ("Left", lambda: self.seek(self.pos - 1)), ("Right", lambda: self.seek(self.pos + 1)),
                        ("[", lambda: self.jump(-1)), ("]", lambda: self.jump(1)), ("Home", lambda: self.seek(0)),
                        ("I", lambda: self.cut_btn.setChecked(not self.cut)), ("M", lambda: self.set_mode(1 - self.mode)),
                        ("P", self.pin_current), ("F11", self._full_screen), ("Ctrl+E", self.export_csv), ("Ctrl+S", self.save_picture),
                        (QKeySequence.Quit, self.close)]:
            QShortcut(QKeySequence(key), self, activated=fn)

    def _menu(self) -> QMenu:
        m = QMenu(self)
        m.setFont(T.font(10.5))

        def add(text, fn, check=None):
            a = QAction(tr(text), m)
            if check is not None:
                a.setCheckable(True)
                a.setChecked(check)
            a.triggered.connect(lambda _=False: fn())
            m.addAction(a)

        add("Create shortcut", self.create_shortcut)
        add("Remove shortcut", self.remove_shortcut)
        m.addSeparator()
        add("Save picture", self.save_picture)
        add("Export track as CSV", self.export_csv)
        add("Export track as JSON", self.export_json)
        m.addSeparator()
        add("Full screen", self._full_screen, self.isFullScreen())
        add("Reduce motion", lambda: self.set_still(not self.still), self.still)
        m.addSeparator()
        add("Keyboard shortcuts", lambda: self._info("Keyboard shortcuts", tr(
            "Space  play or pause\nLeft, Right  step\n[ , ]  previous or next phase\nHome  back to birth\nI  look inside\n"
            "M  simple or advanced\nP  keep for comparison\nF11  full screen")))
        add("About the physics", lambda: self._info("About the physics", i18n.TR["PHYSICS"] if i18n.lang() == "tr" else i18n.PHYSICS_EN))
        add("About CosmicStudio", lambda: self._info("About CosmicStudio", (
            f"<h3>CosmicStudio {cs.__version__}</h3><p>Bayram Kotan, MIT</p>"
            "<p><a href='https://github.com/bayramkotan/CosmicStudio'>github.com/bayramkotan/CosmicStudio</a></p>")))
        m.addSeparator()
        add("Quit", self.close)
        return m

    # ================================================================== arrangement
    def eventFilter(self, obj, e):
        if obj is self.stage and e.type() == QEvent.Resize:
            self._arrange()
        return super().eventFilter(obj, e)

    def _arrange(self) -> None:
        st = self.stage
        w, h = st.width(), st.height()
        deck = 118
        self.top.setGeometry(0, 8, w, 48)
        body = h - 62 - deck
        self.deck.setGeometry(0, h - deck, w, deck)
        if self.mode == 0:
            left, right = min(390, int(w * 0.31)), 246
            self.story.setGeometry(0, 62, left, body)
            self.chooser.setGeometry(w - right, 62, right, body)
        else:
            left, right = 316, max(400, min(620, int(w * 0.40)))
            self.values.setGeometry(0, 62, left, body)
            self.data.setGeometry(w - right, 62, right, body)
        st.set_margins(left + 16, 62, right + 16, deck + 22)
        self.caption.setGeometry(left + 16, h - deck - 24, w - left - right - 32, 20)
        self._place_legend()
        self._place_toast()

    def _place_legend(self) -> None:
        self.legend.adjustSize()
        self.legend.move(self.stage.left, self.stage.height() - self.stage.bottom - self.legend.height())

    def _place_toast(self) -> None:
        self.toast.adjustSize()
        self.toast.move((self.stage.width() - self.toast.width()) // 2, self.stage.height() - 118 - self.toast.height() - 30)

    def _apply_mode(self) -> None:
        simple = self.mode == 0
        for w, on in [(self.story, simple), (self.chooser, simple), (self.values, not simple), (self.data, not simple),
                      (self.scale_btn, not simple)]:
            w.setVisible(on)
        self.ribbon.plain = simple
        self._arrange()

    def set_mode(self, mode: int) -> None:
        self.mode = mode
        self.cfg.setValue("mode", mode)
        self.mode_pick.set_index(mode)
        if mode == 1:
            self.end_tour()
        self._apply_mode()
        self._show()

    def set_tab(self, i: int) -> None:
        self.tab = i
        self.tab_pick.set_index(i)
        self.pages.setCurrentIndex(i)
        self.whole.setVisible(i == 0)
        self._show()

    def set_language(self, lang: str) -> None:
        i18n.set_lang(lang)
        self.cfg.setValue("lang", lang)
        self._build()
        self._feed()

    def set_cut(self, on: bool) -> None:
        self.cut = on
        self.stage.set_cut(on)
        self.cut_btn.setChecked(on)
        self._show()

    def set_still(self, on: bool) -> None:
        self.still = self.stage.still = on
        self.cfg.setValue("still", "true" if on else "false")

    def _set_true_time(self, on: bool) -> None:
        self.true_time = on
        self.ribbon.set_true_time(on)
        self.say(tr("The strip is to scale in time.") if on
                 else tr("Each phase is given room to be seen; the strip is not to scale in time."))

    def _next_speed(self) -> None:
        self.speed = SPEEDS[(SPEEDS.index(self.speed) + 1) % len(SPEEDS)]
        self._speed_text()

    def _speed_text(self) -> None:
        self.speed_btn.setText(f"{num(self.speed)}×")
        self.speed_btn.updateGeometry()
        self.speed_btn.update()

    def _full_screen(self) -> None:
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    # ================================================================== the star
    def set_mass(self, m: float) -> None:
        if abs(m - self.mass) > 1e-9:
            self.end_tour()
            self.mass = m
            self._sync()
            self._recompute.start()

    def set_z(self, z: float) -> None:
        self.z = z
        self._recompute.start()

    def _set_eta(self, v: float) -> None:
        self.eta = round(v * 3, 1)
        self.eta_text.setText(num(self.eta))
        self._recompute.start()

    def load_preset(self, pr: cs.Preset) -> None:
        self.end_tour()
        self.mass = pr.mass
        self.z = min(Z_CHOICES, key=lambda c: abs(math.log10(c / pr.z)))
        self._rebuild(reset=True)
        self.seek(self._today(pr))

    def _today(self, pr: cs.Preset) -> float:
        """The moment in the star's life that looks most like the star in the sky now."""
        ss = self.track.samples
        if pr.key == "sun":
            return float(next(i for i, s in enumerate(ss) if s.t >= 4570))
        teff, radius = TODAY[pr.key]
        return float(min((i for i, s in enumerate(ss) if s.kw <= 9), key=lambda i: (
            3 * abs(math.log10(ss[i].teff / teff)) + abs(math.log10(ss[i].radius / radius)), i)))

    def _sync(self) -> None:
        self.mass_slider.set_value(mass_to_slider(self.mass))
        self.mass_text.setText(f"{num(self.mass)} {tr('× the Sun')}")
        for pr, it in self.items:
            it.setChecked(abs(pr.mass - self.mass) < 1e-9)
        self.mass_box.blockSignals(True)
        self.mass_box.setValue(self.mass)
        self.mass_box.blockSignals(False)
        self.z_box.setCurrentIndex(Z_CHOICES.index(self.z))
        i = next((i for i, (pr, _) in enumerate(self.items) if abs(pr.mass - self.mass) < 1e-9), -1)
        self.star_box.setCurrentIndex(i + 1)

    def _rebuild(self, reset: bool = False) -> None:
        keep = 0.0
        if self.track is not None and not reset:
            keep = self.ribbon.story_of(self.pos)
        self.track = cs.evolve(self.mass, self.z, eta=self.eta)
        self._feed(None if reset else keep)

    def _feed(self, story: Optional[float] = -1.0) -> None:
        """Hand the track to every view. `story` < 0 keeps the position, None starts over."""
        t = self.track
        self.ribbon.set_track(t)
        if story is None:
            self.pos = 0.0
        elif story >= 0:
            self.pos = self.ribbon.index_at_story(story)
        self.hr.set_metallicity(self.z)
        self.hr.set_track(t)
        self.hr.set_pinned(self.pinned)
        self.history.set_track(t, self.ribbon._story, self.ribbon.index_at_story)
        self.set_tab(self.tab)
        self._fill_table()
        self._sync()
        f = t.final
        if f.kw >= 10:
            text = f"{tr('Ends as')}: {i18n.story(f.kw)[0].lower() if i18n.lang() == 'en' else i18n.story(f.kw)[0]}"
            if f.kw < 15:
                text += f", {num(f.mass, 2)} {tr('× the Sun')}"
        else:
            text = tr("Still burning when the simulation ends")
        self.fate.setText(text)
        self._show()

    def _fill_table(self) -> None:
        t = self.track
        self.table.setRowCount(len(t.phases))
        for r, ph in enumerate(t.phases):
            last = r == len(t.phases) - 1 and ph.kw >= 10
            cells = [i18n.phase_name(cs.phase_info(ph.kw)), i18n.span(ph.start), tr("forever") if last else i18n.span(ph.duration)]
            for c, text in enumerate(cells):
                it = QTableWidgetItem(text)
                if c == 0 and ph.kw < 13:
                    s = t.samples[(ph.start_index + ph.end_index) // 2]
                    it.setForeground(QColor(*blackbody(s.teff)))
                self.table.setItem(r, c, it)
        self.table.verticalHeader().setDefaultSectionSize(34)
        for c, m in enumerate([QHeaderView.Stretch, QHeaderView.ResizeToContents, QHeaderView.ResizeToContents]):
            self.table.horizontalHeader().setSectionResizeMode(c, m)

    def current(self) -> cs.Sample:
        ss = self.track.samples
        i = max(0, min(len(ss) - 1, int(self.pos)))
        a, f = ss[i], self.pos - i
        if f > 0 and i + 1 < len(ss) and ss[i + 1].kw == a.kw:
            return self.track.at(a.t + f * (ss[i + 1].t - a.t))
        return a

    # ================================================================== showing
    def _show(self) -> None:
        s = self.current()
        self.stage.set_sample(s, self.track.initial_mass, self.track.death_time)
        lit = T.set_light(s.teff if s.kw <= 12 else 7000.0)
        self.ribbon.set_position(self.pos)
        if self.mode == 0:
            self._show_story(s)
        else:
            self._show_values(s)
        self._show_legend(s)
        if s.kw == 14:
            self.caption.setText(tr("Glowing gas is drawn so the black hole can be seen; a lone one is dark"))
        elif self.cut and shells(s, self.track.initial_mass)[1]:
            self.caption.setText(tr("The core is drawn larger than it is"))
        else:
            self.caption.setText(tr("Sizes are on a logarithmic scale"))
        if lit:
            for w in (self.top, self.story, self.chooser, self.values, self.data, self.deck):
                if w.isVisible():
                    for c in w.findChildren(QWidget):
                        c.update()

    def _show_story(self, s: cs.Sample) -> None:
        name, text = i18n.story(s.kw)
        self.tour_label.setText(tr(self.tour) if self.tour else "")
        self.tour_label.setVisible(bool(self.tour))
        self.stop_tour.setVisible(bool(self.tour))
        self.go_on.setVisible(bool(self.tour) and self.hold > time.monotonic())
        self.name.setText(name)
        self.age.setText(i18n.age(s.t))
        self.text.setText(text)
        sun = tr("× the Sun")
        if s.kw >= 14:
            width = f"{num(2 * 2.953 * s.mass, 2)} {tr('km across')}" if s.kw == 14 else "–"
            light, surface = tr("almost no light"), tr("no surface")
        elif s.kw == 13:
            width = f"{num(round(2 * s.radius * 695700), 2)} {tr('km across')}"
            light = tr("almost no light") if s.luminosity < 1e-3 else f"{num(s.luminosity)} {sun}"
            surface = self._degrees(s.teff)
        else:
            width = tr("about the size of Earth") if s.kw >= 10 else f"{num(s.radius)} {sun}"
            light = tr("almost no light") if s.luminosity < 1e-3 else f"{num(s.luminosity)} {sun}"
            surface = self._degrees(s.teff)
        for k, t in [("Width", width), ("Brightness", light), ("Surface", surface),
                     ("Mass", f"{num(s.mass)} {sun}" if s.kw < 15 else "–")]:
            self.facts[k].setText(rich(t))
        eaten = [tr(n) for r, n in PLANETS if s.radius > r]
        if eaten:
            names = eaten[0] if len(eaten) == 1 else ", ".join(eaten[:-1]) + tr(" and ") + eaten[-1]
            self.swallow.setText(f"{tr('In the Sun' + chr(39) + 's place it would swallow')} {names}")
        else:
            self.swallow.setText("")

    @staticmethod
    def _degrees(k: float) -> str:
        c = k - 273
        return f"{num(round(c, -2 if c < 1e5 else -3))} °C"

    def _show_values(self, s: cs.Sample) -> None:
        self.pro_name.setText(i18n.phase_name(s.phase))
        self.pro_text.setText(i18n.phase_desc(s.phase))
        star = s.kw <= 9
        logg = 4.438 + math.log10(s.mass / s.radius ** 2) if 0 < s.mass and s.kw < 14 else None
        for k, t in {
            "Age": i18n.span(s.t),
            "Mass": f"{fixed(s.mass, 3)} M☉",
            "Core mass": f"{fixed(s.core_mass, 3)} M☉" if star and s.core_mass > 0 else "–",
            "Luminosity": f"{num(s.luminosity)} L☉" if s.kw < 14 else "–",
            "Radius": f"{num(s.radius)} R☉" if s.kw < 15 else "–",
            "Surface temperature": f"{num(s.teff)} K" if s.kw < 14 else "–",
            "Spectral type": s.spectral_type if star else "–",
            "Surface gravity": f"log g = {fixed(logg, 2)}" if logg is not None else "–",
            "Wind": f"{num(s.mdot)} M☉/{tr('yr')}" if star and s.mdot > 0 else "–",
            "Convective envelope": f"{fixed(s.envelope_mass, 3)} M☉" if star and s.envelope_mass > 1e-6 else "–",
        }.items():
            self.v[k].setText(rich(t))
        if self.tab == 0:
            self.hr.set_position(self.pos)
        elif self.tab == 1:
            self.history.set_position(self.pos)
        elif self.tab == 2:
            self._show_interior(s)
        else:
            r = next((i for i, p in enumerate(self.track.phases) if self.pos < p.end_index), len(self.track.phases) - 1)
            if self.table.currentRow() != r:
                self.table.selectRow(r)

    def _show_interior(self, s: cs.Sample) -> None:
        young = s.kw <= 1
        b = s if young else self.track.samples[0]
        pr = cs.interior(b.mass, b.radius, x=0.76 - 3 * self.z, z=self.z, points=160)
        self.profile.set_profile(pr)
        for k, t in [("Central temperature", f"{num(pr.central_temperature)} K"), ("Central density", f"{num(pr.central_density)} g/cm³"),
                     ("Central pressure", f"{num(pr.central_pressure)} dyn/cm²"), ("Gas pressure share", f"{num(100 * pr.beta, 4)} %"),
                     ("Fusion luminosity", f"{num(pr.nuclear_luminosity)} L☉")]:
            self.c[k].setText(rich(t))
        self.profile_note.setText(
            tr("Eddington's model (polytrope n = 3) scaled to the star's present mass and radius. Good to a factor of a few.") if young
            else tr("One polytrope cannot describe a star after the main sequence, so this is the star as it was at birth."))

    def _show_legend(self, s: cs.Sample) -> None:
        ls = shells(s, self.track.initial_mass)[0] if self.cut else []
        key = tuple(x.name for x in ls)
        if key == self._legend_key:
            return
        self._legend_key = key
        while self.legend_box.count():
            w = self.legend_box.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        for x in ls:
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(6)
            h.addWidget(Swatch(QColor.fromRgbF(*x.rgb).name()))
            h.addWidget(label(tr(x.name), 10.5, name="second"))
            self.legend_box.addWidget(row)
        self.legend.setVisible(bool(ls))
        QTimer.singleShot(0, self._place_legend)

    def say(self, text: str) -> None:
        self.toast.setText(text)
        self._place_toast()
        self.toast.show()
        self.toast.raise_()
        t = self.toast
        QTimer.singleShot(4500, lambda: t.hide() if t is self.toast and t.text() == text else None)

    # ================================================================== playing
    def toggle_play(self) -> None:
        self._set_playing(not self.playing)

    def _set_playing(self, on: bool) -> None:
        if on and self.pos >= len(self.track.samples) - 1:
            self.pos = 0.0
        self.playing = on
        self._last = time.monotonic()
        self.play_btn.kind = "pause" if on else "play"
        self.play_btn.setToolTip(tr("Pause") if on else tr("Play"))
        self.play_btn.update()
        self._clock.start() if on else self._clock.stop()

    def _advance(self, dt: Optional[float] = None) -> None:
        now = time.monotonic()
        dt = min(0.1, now - self._last) if dt is None else dt
        self._last = now
        if now < self.hold:
            return
        old, end = self.pos, float(len(self.track.samples) - 1)
        self.pos = self.ribbon.index_at_story(self.ribbon.story_of(old) + self.speed * dt / LIFE_SECONDS)
        if self.pos <= old:
            self.pos = min(end, old + 0.05)
        for e in self.track.events:
            if old < e.index <= self.pos:
                self.pos = float(e.index)  # never skip a milestone
                if e.to_kw >= 11 and e.from_kw <= 9:
                    self.stage.burst()
                    self.hold = now + (NOVA_SECONDS + 1 if e.to_kw >= 13 else 10.0) / max(1.0, self.speed)
                if self.tour:
                    self.hold = max(self.hold, now + 9.0)
                break
        self._show()
        if self.pos >= end:
            self._set_playing(False)
            self.end_tour()

    def _continue(self) -> None:
        self.hold = 0.0

    def seek(self, idx: float) -> None:
        self.hold = 0.0
        self.pos = max(0.0, min(float(len(self.track.samples) - 1), idx))
        self._show()

    def jump(self, d: int) -> None:
        starts = [float(p.start_index) for p in self.track.phases]
        if d > 0:
            self.seek(next((s for s in starts if s > self.pos + 1e-6), float(len(self.track.samples) - 1)))
        else:
            self.seek(next((s for s in reversed(starts) if s < self.pos - 1e-6), 0.0))

    def start_tour(self, name: str, mass: float) -> None:
        self.mass, self.z = mass, 0.02
        self.tour = None
        self._rebuild(reset=True)
        self.tour = name
        self.hold = time.monotonic() + 7.0
        self._show()
        self._set_playing(True)

    def end_tour(self) -> None:
        if self.tour:
            self.tour, self.hold = None, 0.0
            self._set_playing(False)
            self._show()

    # ================================================================== comparing
    def pin_current(self) -> None:
        if len(self.pinned) >= len(T.COMPARE):
            self.say(tr("Six stars is the limit. Remove one first."))
            return
        used = {c for _, c in self.pinned}
        self.pinned.append((self.track, next(c for c in T.COMPARE if c not in used)))
        self._render_pinned()
        self.hr.set_pinned(self.pinned)

    def _unpin(self, k: int) -> None:
        del self.pinned[k]
        self._render_pinned()
        self.hr.set_pinned(self.pinned)

    def _render_pinned(self) -> None:
        while self.pin_box.count():
            w = self.pin_box.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        for k, (t, colour) in enumerate(self.pinned):
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.addWidget(Swatch(colour))
            h.addWidget(label(f"{num(t.initial_mass)} M☉, Z = {num(t.z)}", 10.5))
            h.addStretch(1)
            b = TextButton(tr("Remove"), size=10)
            b.clicked.connect(lambda _=False, k=k: QTimer.singleShot(0, lambda: self._unpin(k)))
            h.addWidget(b)
            self.pin_box.addWidget(row)

    # ================================================================== files
    def _save_as(self, ext: str) -> str:
        return QFileDialog.getSaveFileName(self, "CosmicStudio", f"cosmicstudio_{self.track.initial_mass:g}Msun.{ext}", f"*.{ext}")[0]

    def export_csv(self) -> None:
        if path := self._save_as("csv"):
            self.track.to_csv(path)
            self.say(f"{tr('Saved')}: {path}")

    def export_json(self) -> None:
        if path := self._save_as("json"):
            self.track.to_json(path)
            self.say(f"{tr('Saved')}: {path}")

    def save_picture(self) -> None:
        if path := self._save_as("png"):
            self.toast.hide()
            self.grab().save(path)
            self.say(f"{tr('Saved')}: {path}")

    def create_shortcut(self) -> None:
        from cosmicstudio import shortcut

        try:
            shortcut.create()
            self.say(tr("Shortcut created in the application menu and on the desktop."))
        except Exception as e:  # the reason belongs on screen, whatever the platform threw
            self.say(f"{tr('Could not create the shortcut')}: {e}")

    def remove_shortcut(self) -> None:
        from cosmicstudio import shortcut

        self.say(tr("Shortcut removed.") if shortcut.remove() else tr("There was no shortcut to remove."))

    def _info(self, title: str, text: str) -> None:
        b = QMessageBox(self)
        b.setWindowTitle(tr(title))
        b.setFont(T.font(10.5))
        b.setText(text)
        b.exec()

    def closeEvent(self, e):
        self._clock.stop()
        self.stage.stop()
        super().closeEvent(e)


def prepare(app: QApplication) -> None:
    """Fonts, palette and style shared by the app and its tests."""
    T.load_fonts()
    app.setApplicationName("CosmicStudio")
    app.setDesktopFileName("cosmicstudio")
    app.setStyle("Fusion")
    pal = QPalette()
    for role, c in [(QPalette.Window, T.RAISED), (QPalette.Base, T.RAISED), (QPalette.Text, T.TEXT), (QPalette.WindowText, T.TEXT),
                    (QPalette.Button, T.LINE), (QPalette.ButtonText, T.TEXT), (QPalette.ToolTipBase, T.RAISED),
                    (QPalette.ToolTipText, T.TEXT), (QPalette.Link, "#8fc7ff")]:
        pal.setColor(role, QColor(c))
    app.setPalette(pal)
    app.setFont(T.font(10.5))
    app.setStyleSheet(T.stylesheet())
    app.setWindowIcon(QIcon(str(ICON)))


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    mass, z = 1.0, 0.02
    if args:
        try:
            mass = float(args[0])
        except ValueError:
            try:
                pr = cs.preset(args[0])
            except KeyError as e:
                print(f"cosmicstudio: {e.args[0]}", file=sys.stderr)
                return 2
            mass, z = pr.mass, min(Z_CHOICES, key=lambda c: abs(math.log10(c / pr.z)))
    if sys.platform == "win32":  # own taskbar icon instead of Python's
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("KotanTech.CosmicStudio")
    app = QApplication.instance() or QApplication(sys.argv[:1])
    prepare(app)
    w = MainWindow(mass=max(0.1, min(150.0, mass)), z=z)
    w.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
