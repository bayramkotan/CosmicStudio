"""CosmicStudio desktop application."""
from __future__ import annotations

import math
import sys
from typing import List, Optional, Sequence, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QIcon, QKeySequence, QPainter, QPalette, QPixmap, QRadialGradient
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QButtonGroup, QComboBox, QFileDialog, QFrame,
                               QGridLayout, QHBoxLayout, QHeaderView, QLabel, QMainWindow, QMessageBox, QPushButton,
                               QScrollArea, QSlider, QTableWidget, QTableWidgetItem, QTabWidget,
                               QVBoxLayout, QWidget)

import cosmicstudio as cs

from . import theme as T
from .charts import History, ProfileChart, Timeline
from .hr import HRDiagram
from .star import StarView
from .util import fmt_age, fmt_dur, fmt_num, mass_to_slider, slider_to_mass

Z_CHOICES = [(0.0001, "10⁻⁴"), (0.001, "0.001"), (0.004, "0.004"), (0.008, "0.008"), (0.02, "0.02"), (0.03, "0.03")]
Z_NOTES = {
    0.0001: "extremely metal-poor, like the first star clusters",
    0.001: "metal-poor, like a globular cluster",
    0.004: "like the Small Magellanic Cloud",
    0.008: "like the Large Magellanic Cloud",
    0.02: "solar (the reference value of the fits)",
    0.03: "metal-rich, like the inner Galactic disc",
}
SPEEDS = [("½×", 0.5), ("1×", 1.0), ("2×", 2.0), ("4×", 4.0), ("8×", 8.0)]


def app_icon() -> QIcon:
    pm = QPixmap(256, 256)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    c = QPointF(128, 128)
    g = QRadialGradient(c, 120)
    g.setColorAt(0.0, QColor(255, 246, 225))
    g.setColorAt(0.35, QColor(255, 190, 100))
    g.setColorAt(0.7, QColor(230, 110, 60, 160))
    g.setColorAt(1.0, QColor(230, 110, 60, 0))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawEllipse(c, 120, 120)
    p.setBrush(QColor(T.INK))
    p.drawPie(QRectF(38, 38, 180, 180), -10 * 16, 100 * 16)
    p.setBrush(QColor(205, 225, 255))
    p.drawEllipse(c, 22, 22)
    p.end()
    return QIcon(pm)


def panel() -> QFrame:
    f = QFrame()
    f.setObjectName("panel")
    return f


def eyebrow(text: str) -> QLabel:
    l = QLabel(text.upper())
    l.setObjectName("eyebrow")
    return l


class Metric(QWidget):
    def __init__(self, title: str):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(1)
        self.t = eyebrow(title)
        self.v = QLabel("—")
        self.v.setFont(T.font(12, 600, mono=True))
        v.addWidget(self.t)
        v.addWidget(self.v)

    def set(self, text: str, color: Optional[str] = None) -> None:
        self.v.setText(text)
        self.v.setStyleSheet(f"color: {color};" if color else "")


class PinnedRow(QWidget):
    def __init__(self, text: str, color: str, on_remove):
        super().__init__()
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        dot = QLabel("●")
        dot.setStyleSheet(f"color: {color}; font-size: 11pt;")
        lab = QLabel(text)
        lab.setObjectName("muted")
        rm = QPushButton("×")
        rm.setObjectName("ghost")
        rm.setFixedWidth(24)
        rm.setToolTip("Remove")
        rm.clicked.connect(on_remove)
        h.addWidget(dot)
        h.addWidget(lab, 1)
        h.addWidget(rm)


class MainWindow(QMainWindow):
    def __init__(self, mass: float = 1.0, z: float = 0.02):
        super().__init__()
        self.setWindowTitle("CosmicStudio")
        self.setWindowIcon(app_icon())
        self.resize(1480, 900)
        self.mass = mass
        self.z = z
        self.eta = 0.5
        self.track: Optional[cs.Track] = None
        self.pos = 0.0
        self.speed = 1.0
        self.playing = False
        self.pinned: List[Tuple[cs.Track, str]] = []
        self._recompute = QTimer(self, singleShot=True, interval=40)
        self._recompute.timeout.connect(self._rebuild)
        self._clock = QTimer(self, interval=33)
        self._clock.timeout.connect(self._advance)

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(14, 10, 14, 14)
        outer.setSpacing(12)
        outer.addWidget(self._sidebar())
        outer.addLayout(self._center(), 1)
        outer.addWidget(self._inspector())
        self._menus()
        self.hr.set_metallicity(self.z)
        self._sync_controls()
        self._rebuild(reset=True)

    # ================================================================== layout
    def _sidebar(self) -> QWidget:
        box = panel()
        box.setFixedWidth(300)
        bl = QVBoxLayout(box)
        bl.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setStyleSheet("background: transparent;")
        scroll.setWidget(inner)
        bl.addWidget(scroll)
        v = QVBoxLayout(inner)
        v.setContentsMargins(18, 18, 14, 16)
        v.setSpacing(8)

        brand = QLabel("CosmicStudio")
        brand.setFont(T.font(15, 700, spacing=-0.2))
        sub = QLabel("The life of a star, from birth to remnant")
        sub.setObjectName("dim")
        sub.setFont(T.font(9))
        v.addWidget(brand)
        v.addWidget(sub)
        v.addSpacing(14)

        v.addWidget(eyebrow("Initial mass"))
        self.mass_label = QLabel()
        self.mass_label.setFont(T.font(26, 600, mono=True))
        v.addWidget(self.mass_label)
        self.mass_slider = QSlider(Qt.Horizontal)
        self.mass_slider.setRange(0, 1000)
        self.mass_slider.valueChanged.connect(self._on_mass_slider)
        v.addWidget(self.mass_slider)
        ticks = QHBoxLayout()
        for t in ["0.1", "1", "10", "100 M☉"]:
            l = QLabel(t)
            l.setObjectName("dim")
            l.setFont(T.font(7.5, 500, mono=True))
            ticks.addWidget(l)
            if t != "100 M☉":
                ticks.addStretch(1)
        v.addLayout(ticks)
        self.mass_fate = QLabel()
        self.mass_fate.setObjectName("muted")
        self.mass_fate.setWordWrap(True)
        v.addWidget(self.mass_fate)
        v.addSpacing(10)

        v.addWidget(eyebrow("Known stars"))
        grid = QGridLayout()
        grid.setSpacing(6)
        self.preset_group = QButtonGroup(self)
        self.preset_group.setExclusive(False)
        for i, pr in enumerate(cs.presets()):
            b = QPushButton(pr.name)
            b.setObjectName("chip")
            b.setFont(T.font(9, 500))
            b.setToolTip(f"{pr.mass:g} M☉ · Z = {pr.z:g}\n{pr.note}")
            b.clicked.connect(lambda _=False, pr=pr: self.load_preset(pr))
            grid.addWidget(b, i // 2, i % 2)
        v.addLayout(grid)
        v.addSpacing(10)

        v.addWidget(eyebrow("Metallicity Z"))
        row = QGridLayout()
        row.setSpacing(6)
        self.z_group = QButtonGroup(self)
        for k, (zval, lab) in enumerate(Z_CHOICES):
            b = QPushButton(lab)
            b.setCheckable(True)
            b.setObjectName("chip")
            b.setFont(T.font(9, 600, mono=True))
            b.clicked.connect(lambda _=False, zv=zval: self.set_z(zv))
            self.z_group.addButton(b)
            b.setProperty("z", zval)
            row.addWidget(b, k // 3, k % 3)
        v.addLayout(row)
        self.z_note = QLabel()
        self.z_note.setObjectName("dim")
        self.z_note.setWordWrap(True)
        v.addWidget(self.z_note)
        v.addSpacing(10)

        v.addWidget(eyebrow("Stellar winds"))
        wr = QHBoxLayout()
        self.eta_slider = QSlider(Qt.Horizontal)
        self.eta_slider.setRange(0, 30)
        self.eta_slider.setValue(5)
        self.eta_slider.valueChanged.connect(self._on_eta)
        self.eta_label = QLabel("η 0.5")
        self.eta_label.setFont(T.font(10, 600, mono=True))
        self.eta_label.setFixedWidth(52)
        self.eta_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        wr.addWidget(self.eta_slider, 1)
        wr.addWidget(self.eta_label)
        v.addLayout(wr)
        hint = QLabel("Reimers efficiency on the giant branches; 0 turns every wind off.")
        hint.setObjectName("dim")
        hint.setWordWrap(True)
        v.addWidget(hint)
        v.addSpacing(10)

        head = QHBoxLayout()
        head.addWidget(eyebrow("Compare"))
        head.addStretch(1)
        pin = QPushButton("Pin track")
        pin.setObjectName("chip")
        pin.setFont(T.font(9, 500))
        pin.setToolTip("Keep this track on the diagram and try another star (P)")
        pin.clicked.connect(self.pin_current)
        head.addWidget(pin)
        v.addLayout(head)
        self.pinned_box = QVBoxLayout()
        self.pinned_box.setSpacing(2)
        v.addLayout(self.pinned_box)
        self.pinned_empty = QLabel("Pin a track to overlay several stars on the H–R diagram.")
        self.pinned_empty.setObjectName("dim")
        self.pinned_empty.setWordWrap(True)
        v.addWidget(self.pinned_empty)

        v.addStretch(1)
        cite = QLabel(f"Engine {cs.CORE_VERSION} · Hurley, Pols & Tout (2000) SSE formulae")
        cite.setObjectName("dim")
        cite.setWordWrap(True)
        cite.setFont(T.font(7.5))
        v.addWidget(cite)
        return box

    def _center(self):
        col = QVBoxLayout()
        col.setSpacing(12)

        top = panel()
        tv = QVBoxLayout(top)
        tv.setContentsMargins(18, 14, 18, 10)
        tv.setSpacing(6)
        head = QHBoxLayout()
        self.phase_dot = QLabel("●")
        self.phase_dot.setFont(T.font(13))
        self.phase_name = QLabel()
        self.phase_name.setFont(T.font(15, 650))
        self.phase_desc = QLabel()
        self.phase_desc.setObjectName("muted")
        self.phase_desc.setWordWrap(True)
        left = QVBoxLayout()
        left.setSpacing(2)
        l1 = QHBoxLayout()
        l1.setSpacing(8)
        l1.addWidget(self.phase_dot)
        l1.addWidget(self.phase_name)
        l1.addStretch(1)
        left.addLayout(l1)
        left.addWidget(self.phase_desc)
        head.addLayout(left, 1)
        self.whole_btn = QPushButton("Whole life")
        self.whole_btn.setObjectName("chip")
        self.whole_btn.setFont(T.font(9, 500))
        self.whole_btn.setCheckable(True)
        self.whole_btn.setToolTip("Zoom out to include the white-dwarf cooling track (W)")
        self.whole_btn.toggled.connect(lambda on: self.hr.set_whole_life(on))
        head.addWidget(self.whole_btn, 0, Qt.AlignTop)
        head.addSpacing(12)
        right = QVBoxLayout()
        right.setSpacing(0)
        a = eyebrow("Age")
        a.setAlignment(Qt.AlignRight)
        self.age_label = QLabel()
        self.age_label.setFont(T.font(22, 600, mono=True))
        self.age_label.setAlignment(Qt.AlignRight)
        right.addWidget(a)
        right.addWidget(self.age_label)
        head.addLayout(right)
        tv.addLayout(head)
        self.hr = HRDiagram()
        self.hr.scrubbed.connect(lambda i: self.seek(float(i)))
        tv.addWidget(self.hr, 1)
        col.addWidget(top, 1)

        bottom = panel()
        bv = QVBoxLayout(bottom)
        bv.setContentsMargins(16, 10, 16, 12)
        bv.setSpacing(4)
        ctl = QHBoxLayout()
        ctl.setSpacing(8)
        self.play_btn = QPushButton("Play")
        self.play_btn.setObjectName("primary")
        self.play_btn.setFixedWidth(92)
        self.play_btn.clicked.connect(self.toggle_play)
        back = QPushButton("⟲")
        back.setToolTip("Back to the zero-age main sequence (Home)")
        back.clicked.connect(lambda: self.seek(0.0))
        prev = QPushButton("‹")
        prev.setToolTip("Previous phase ([)")
        prev.clicked.connect(lambda: self.jump_phase(-1))
        nxt = QPushButton("›")
        nxt.setToolTip("Next phase (])")
        nxt.clicked.connect(lambda: self.jump_phase(1))
        for b in (back, prev, nxt):
            b.setFixedWidth(38)
        ctl.addWidget(self.play_btn)
        ctl.addWidget(back)
        ctl.addWidget(prev)
        ctl.addWidget(nxt)
        ctl.addSpacing(10)
        self.speed_box = QComboBox()
        for lab, _ in SPEEDS:
            self.speed_box.addItem(lab)
        self.speed_box.setCurrentIndex(1)
        self.speed_box.currentIndexChanged.connect(lambda i: setattr(self, "speed", SPEEDS[i][1]))
        ctl.addWidget(QLabel("Speed"))
        ctl.addWidget(self.speed_box)
        ctl.addStretch(1)
        self.milestone = QLabel()
        self.milestone.setObjectName("muted")
        ctl.addWidget(self.milestone)
        bv.addLayout(ctl)
        self.timeline = Timeline()
        self.timeline.scrubbed.connect(self.seek)
        bv.addWidget(self.timeline)
        col.addWidget(bottom)
        return col

    def _inspector(self) -> QWidget:
        box = panel()
        box.setFixedWidth(380)
        v = QVBoxLayout(box)
        v.setContentsMargins(8, 6, 8, 10)
        self.tabs = QTabWidget()
        self.tabs.currentChanged.connect(lambda _i: self._refresh_inspector())
        v.addWidget(self.tabs)

        # --- Star
        star = QWidget()
        sv = QVBoxLayout(star)
        sv.setContentsMargins(8, 8, 8, 4)
        sv.setSpacing(10)
        self.star_view = StarView()
        self.star_view.setMinimumHeight(300)
        sv.addWidget(self.star_view, 1)
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(10)
        self.m = {}
        for i, (k, t) in enumerate([("mass", "Mass"), ("core", "Core mass"), ("lum", "Luminosity"), ("rad", "Radius"),
                                    ("teff", "Surface temp."), ("spec", "Spectral type"), ("mdot", "Wind"),
                                    ("env", "Convective env.")]):
            self.m[k] = Metric(t)
            grid.addWidget(self.m[k], i // 2, i % 2)
        sv.addLayout(grid)
        self.tabs.addTab(star, "Star")

        # --- History
        hist = QWidget()
        hv = QVBoxLayout(hist)
        hv.setContentsMargins(8, 12, 8, 8)
        self.history = History()
        self.history.scrubbed.connect(self.seek)
        hv.addWidget(self.history, 1)
        note = QLabel("Horizontal axis: integration steps, so brief phases get room. Amber: core mass.")
        note.setObjectName("dim")
        note.setWordWrap(True)
        hv.addWidget(note)
        self.tabs.addTab(hist, "History")

        # --- Interior
        inner = QWidget()
        iv = QVBoxLayout(inner)
        iv.setContentsMargins(8, 12, 8, 8)
        iv.setSpacing(8)
        self.profile = ProfileChart()
        iv.addWidget(self.profile, 1)
        cg = QGridLayout()
        cg.setHorizontalSpacing(14)
        cg.setVerticalSpacing(10)
        self.c = {}
        for i, (k, t) in enumerate([("tc", "Central temperature"), ("rhoc", "Central density"), ("pc", "Central pressure"),
                                    ("beta", "Gas pressure fraction"), ("lnuc", "Fusion luminosity"), ("lsse", "Surface luminosity")]):
            self.c[k] = Metric(t)
            cg.addWidget(self.c[k], i // 2, i % 2)
        iv.addLayout(cg)
        self.profile_note = QLabel()
        self.profile_note.setObjectName("dim")
        self.profile_note.setWordWrap(True)
        iv.addWidget(self.profile_note)
        self.tabs.addTab(inner, "Interior")

        # --- Phases
        ph = QWidget()
        pv = QVBoxLayout(ph)
        pv.setContentsMargins(4, 10, 4, 4)
        self.phase_table = QTableWidget(0, 3)
        self.phase_table.setHorizontalHeaderLabels(["PHASE", "STARTS", "LASTS"])
        self.phase_table.verticalHeader().setVisible(False)
        self.phase_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.phase_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.phase_table.setShowGrid(False)
        self.phase_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.phase_table.cellClicked.connect(self._on_phase_row)
        pv.addWidget(self.phase_table, 1)
        self.events_label = QLabel()
        self.events_label.setObjectName("muted")
        self.events_label.setWordWrap(True)
        self.events_label.setTextFormat(Qt.RichText)
        pv.addWidget(self.events_label)
        self.tabs.addTab(ph, "Phases")
        return box

    def _menus(self) -> None:
        mb = self.menuBar()
        f = mb.addMenu("&File")
        for text, fn, key in [("Export track as CSV…", self.export_csv, "Ctrl+E"),
                              ("Export track as JSON…", self.export_json, "Ctrl+Shift+E"),
                              ("Save H–R diagram as image…", self.save_image, "Ctrl+S")]:
            a = QAction(text, self)
            a.setShortcut(QKeySequence(key))
            a.triggered.connect(fn)
            f.addAction(a)
        f.addSeparator()
        q = QAction("Quit", self)
        q.setShortcut(QKeySequence.Quit)
        q.triggered.connect(self.close)
        f.addAction(q)
        s = mb.addMenu("&Simulation")
        for text, fn, key in [("Play / pause", self.toggle_play, "Space"), ("Restart", lambda: self.seek(0), "Home"),
                              ("Previous phase", lambda: self.jump_phase(-1), "["),
                              ("Next phase", lambda: self.jump_phase(1), "]"),
                              ("Step back", lambda: self.seek(self.pos - 1), "Left"),
                              ("Step forward", lambda: self.seek(self.pos + 1), "Right"),
                              ("Pin track", self.pin_current, "P"),
                              ("Whole-life view", lambda: self.whole_btn.toggle(), "W"), ("Clear pinned tracks", self.clear_pinned, "")]:
            a = QAction(text, self)
            if key:
                a.setShortcut(QKeySequence(key))
            a.triggered.connect(fn)
            s.addAction(a)
            self.addAction(a)
        h = mb.addMenu("&Help")
        a = QAction("About the physics", self)
        a.triggered.connect(self.about_physics)
        h.addAction(a)
        a = QAction("About CosmicStudio", self)
        a.triggered.connect(self.about)
        h.addAction(a)

    # ================================================================== state
    def _sync_controls(self) -> None:
        self.mass_slider.blockSignals(True)
        self.mass_slider.setValue(mass_to_slider(self.mass))
        self.mass_slider.blockSignals(False)
        self.mass_label.setText(f"{self.mass:g} M☉")
        for b in self.z_group.buttons():
            b.setChecked(abs(b.property("z") - self.z) < 1e-9)
        self.z_note.setText(f"Z = {self.z:g} — {Z_NOTES.get(self.z, 'custom')}")

    def _on_mass_slider(self, v: int) -> None:
        self.mass = slider_to_mass(v)
        self.mass_label.setText(f"{self.mass:g} M☉")
        self._recompute.start()

    def _on_eta(self, v: int) -> None:
        self.eta = v / 10
        self.eta_label.setText(f"η {self.eta:g}")
        self._recompute.start()

    def set_z(self, z: float) -> None:
        self.z = z
        self._sync_controls()
        self.hr.set_metallicity(z)
        self._recompute.start()

    def load_preset(self, pr: cs.Preset) -> None:
        self.mass = pr.mass
        self.z = min(Z_CHOICES, key=lambda c: abs(math.log10(c[0]) - math.log10(pr.z)))[0] if pr.z not in [c[0] for c in Z_CHOICES] else pr.z
        self._sync_controls()
        self.hr.set_metallicity(self.z)
        self._rebuild(reset=True)
        self.statusBar().showMessage(f"{pr.name}: {pr.note}", 8000)

    def _rebuild(self, reset: bool = False) -> None:
        frac = 0.0
        if self.track is not None and not reset:
            frac = self.pos / max(1, len(self.track.samples) - 1)
        self.track = cs.evolve(self.mass, self.z, eta=self.eta)
        n = len(self.track.samples) - 1
        self.pos = 0.0 if reset else frac * n
        self.hr.set_track(self.track, T.ACCENT)
        self.timeline.set_track(self.track)
        self.history.set_track(self.track)
        self._fill_phase_table()
        fate = self.track.fate
        death = self.track.death_time
        txt = f"Ends as a <b style='color:{fate.color}'>{fate.name.lower()}</b>"
        if death is not None:
            txt += f" after {fmt_dur(death)}"
            if 10 <= self.track.final.kw < 15:
                txt += f" · {self.track.final.mass:.2f} M☉"
        else:
            txt += " — still burning at the end of the run"
        self.mass_fate.setText(txt)
        self._show()

    def _fill_phase_table(self) -> None:
        t = self.track
        self.phase_table.setRowCount(len(t.phases))
        for r, ph in enumerate(t.phases):
            info = cs.phase_info(ph.kw)
            it = QTableWidgetItem(f"●  {info.name}")
            it.setForeground(QColor(info.color))
            self.phase_table.setItem(r, 0, it)
            self.phase_table.setItem(r, 1, QTableWidgetItem(fmt_age(ph.start)))
            last = "" if ph.kw >= 10 and r == len(t.phases) - 1 else fmt_dur(ph.duration)
            self.phase_table.setItem(r, 2, QTableWidgetItem(last))
            self.phase_table.item(r, 1).setFont(T.font(9, 500, mono=True))
            self.phase_table.item(r, 2).setFont(T.font(9, 500, mono=True))
        self.phase_table.resizeColumnsToContents()
        self.phase_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        lines = [f"<span style='color:{T.TEXT_3}'>{n}</span>&nbsp; {fmt_age(e.t)} — {e.label}"
                 for n, e in enumerate(t.events, 1)]
        self.events_label.setText("<br>".join(lines))

    def _on_phase_row(self, row: int, _col: int) -> None:
        self.seek(float(self.track.phases[row].start_index))

    def current(self) -> cs.Sample:
        t = self.track
        i = int(math.floor(self.pos))
        i = max(0, min(len(t.samples) - 1, i))
        a = t.samples[i]
        if i + 1 < len(t.samples):
            b = t.samples[i + 1]
            f = self.pos - i
            if a.kw == b.kw and 0 < f < 1:
                return t.at(a.t + f * (b.t - a.t))
        return a

    def _remnant_born(self) -> Optional[float]:
        return self.track.death_time

    def _show(self) -> None:
        s = self.current()
        info = s.phase
        self.phase_dot.setStyleSheet(f"color: {info.color};")
        self.phase_name.setText(info.name)
        self.phase_desc.setText(info.description)
        self.age_label.setText(fmt_age(s.t))
        self.hr.set_position(self.pos)
        self.timeline.set_position(self.pos)
        self.history.set_position(self.pos)
        done = [e for e in self.track.events if e.index <= self.pos]
        self.milestone.setText(f"Last milestone: {done[-1].label}" if done else "Zero-age main sequence")
        self._refresh_inspector()

    def _refresh_inspector(self) -> None:
        if self.track is None:
            return
        s = self.current()
        tab = self.tabs.currentIndex()
        if tab == 0:
            self.star_view.set_sample(s, self.track.initial_mass, self._remnant_born())
            self.m["mass"].set(f"{s.mass:.3f} M☉")
            self.m["core"].set(f"{s.core_mass:.3f} M☉" if s.core_mass > 0 else "—")
            self.m["lum"].set(f"{fmt_num(s.luminosity)} L☉")
            self.m["rad"].set(f"{fmt_num(s.radius)} R☉")
            self.m["teff"].set(f"{s.teff:,.0f} K".replace(",", " "))
            self.m["spec"].set(s.spectral_type if s.kw <= 9 else "—")
            self.m["mdot"].set(f"{fmt_num(s.mdot)} M☉/yr" if s.mdot > 0 else "—")
            self.m["env"].set(f"{s.envelope_mass:.3f} M☉" if s.kw <= 9 and s.envelope_mass > 1e-6 else "—")
        elif tab == 2:
            ms = s.kw <= 1
            base = s if ms else self.track.samples[0]
            x = max(0.0, 0.76 - 3 * self.z)
            try:
                prof = cs.interior(base.mass, base.radius, x=x, z=self.z, n=3.0, points=160)
            except Exception:  # pragma: no cover - defensive
                prof = None
            self.profile.set_profile(prof)
            if prof is not None:
                self.c["tc"].set(f"{fmt_num(prof.central_temperature)} K")
                self.c["rhoc"].set(f"{fmt_num(prof.central_density)} g/cm³")
                self.c["pc"].set(f"{fmt_num(prof.central_pressure)} dyn/cm²")
                self.c["beta"].set(f"{prof.beta:.4f}")
                self.c["lnuc"].set(f"{fmt_num(prof.nuclear_luminosity)} L☉")
                self.c["lsse"].set(f"{fmt_num(base.luminosity)} L☉")
            self.profile_note.setText(
                "Eddington standard model (polytrope n = 3) scaled to the star's present mass and radius, "
                "with pp-chain, CNO and triple-alpha rates. A textbook approximation: good to a factor of a few."
                if ms else
                "The star has left the main sequence; its degenerate core and giant envelope are beyond a single "
                "polytrope, so the profile shown is the zero-age main-sequence star.")
        elif tab == 1:
            self.history.set_position(self.pos)

    # ================================================================== playback
    def toggle_play(self) -> None:
        self.playing = not self.playing
        if self.playing and self.pos >= len(self.track.samples) - 1:
            self.pos = 0.0
        self.play_btn.setText("Pause" if self.playing else "Play")
        if self.playing:
            self._clock.start()
        else:
            self._clock.stop()

    def _advance(self) -> None:
        old = self.pos
        n = len(self.track.samples) - 1
        # ~24 integration steps per second at 1×; remnant cooling runs faster
        step = 0.72 * self.speed * (4.0 if self.current().kw >= 10 else 1.0)
        self.pos = min(float(n), self.pos + step)
        for e in self.track.events:
            if old < e.index <= self.pos and e.from_kw <= 9 and e.to_kw in (13, 14, 15):
                self.star_view.supernova()
        self._show()
        if self.pos >= n:
            self.toggle_play()

    def seek(self, idx: float) -> None:
        n = len(self.track.samples) - 1
        self.pos = max(0.0, min(float(n), idx))
        self._show()

    def jump_phase(self, direction: int) -> None:
        starts = [float(ph.start_index) for ph in self.track.phases]
        if direction > 0:
            nxt = [s for s in starts if s > self.pos + 1e-6]
            self.seek(nxt[0] if nxt else float(len(self.track.samples) - 1))
        else:
            prv = [s for s in starts if s < self.pos - 1e-6]
            self.seek(prv[-1] if prv else 0.0)

    # ================================================================== compare
    def pin_current(self) -> None:
        if len(self.pinned) >= len(T.COMPARE):
            self.statusBar().showMessage("At most six pinned tracks.", 4000)
            return
        used = {c for _, c in self.pinned}
        color = next(c for c in T.COMPARE if c not in used)
        self.pinned.append((self.track, color))
        self._render_pinned()

    def clear_pinned(self) -> None:
        self.pinned.clear()
        self._render_pinned()

    def _render_pinned(self) -> None:
        while self.pinned_box.count():
            w = self.pinned_box.takeAt(0).widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        for k, (tr, col) in enumerate(self.pinned):
            text = f"{tr.initial_mass:g} M☉ · Z {tr.z:g} → {tr.fate.code}"
            self.pinned_box.addWidget(PinnedRow(text, col, lambda _=False, k=k: self._unpin(k)))
        self.pinned_empty.setVisible(not self.pinned)
        self.hr.set_pinned(self.pinned)

    def _unpin(self, k: int) -> None:
        if 0 <= k < len(self.pinned):
            self.pinned.pop(k)
            self._render_pinned()

    # ================================================================== export
    def _name(self) -> str:
        return f"cosmicstudio_{self.track.initial_mass:g}Msun_Z{self.track.z:g}"

    def export_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export track", self._name() + ".csv", "CSV (*.csv)")
        if path:
            self.track.to_csv(path)
            self.statusBar().showMessage(f"Saved {path}", 5000)

    def export_json(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export track", self._name() + ".json", "JSON (*.json)")
        if path:
            self.track.to_json(path)
            self.statusBar().showMessage(f"Saved {path}", 5000)

    def save_image(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save H–R diagram", self._name() + "_hr.png", "PNG (*.png)")
        if path:
            pm = self.hr.grab()
            pm.save(path)
            self.statusBar().showMessage(f"Saved {path}", 5000)

    def about_physics(self) -> None:
        QMessageBox.information(
            self, "About the physics",
            "<p><b>Evolution.</b> Stellar tracks come from the analytic Single Stellar Evolution (SSE) formulae of "
            "Hurley, Pols &amp; Tout (2000, MNRAS 315, 543), fitted to detailed models by Pols et al. (1998). "
            "They cover 0.1–100 M☉ and metallicities 10⁻⁴ ≤ Z ≤ 0.03 with 16 stellar types, winds "
            "(Reimers, Vassiliadis &amp; Wood, Nieuwenhuijzen &amp; de Jager, Wolf–Rayet and LBV-like) and the "
            "Belczynski et al. (2002) neutron star / black hole masses.</p>"
            "<p><b>Interior.</b> Lane–Emden polytropes integrated with RK4; the n = 3 Eddington standard model "
            "with ideal gas + radiation pressure and textbook pp, CNO and triple-alpha rates.</p>"
            "<p>Everything runs in a Rust engine that is also on crates.io and npm.</p>")

    def about(self) -> None:
        QMessageBox.about(self, "About CosmicStudio",
                          f"<h3>CosmicStudio {cs.__version__}</h3><p>Interactive stellar evolution.</p>"
                          "<p>Bayram Kotan · MIT License<br>github.com/bayramkotan/CosmicStudio</p>")


def _dark_palette(app: QApplication) -> None:
    pal = QPalette()
    for role, col in [(QPalette.Window, T.INK), (QPalette.Base, T.PANEL), (QPalette.AlternateBase, T.PANEL_2),
                      (QPalette.Text, T.TEXT), (QPalette.WindowText, T.TEXT), (QPalette.Button, T.PANEL_2),
                      (QPalette.ButtonText, T.TEXT), (QPalette.Highlight, T.ACCENT), (QPalette.HighlightedText, "#1b1207"),
                      (QPalette.ToolTipBase, T.PANEL_2), (QPalette.ToolTipText, T.TEXT)]:
        pal.setColor(role, QColor(col))
    app.setPalette(pal)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    mass, z = 1.0, 0.02
    if args:
        try:
            mass = float(args[0])
        except ValueError:
            try:
                pr = cs.preset(args[0])
                mass, z = pr.mass, pr.z
            except KeyError:
                pass
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName("CosmicStudio")
    app.setOrganizationName("Kotan Tech")
    app.setStyle("Fusion")
    app.setFont(T.font(10))
    _dark_palette(app)
    app.setStyleSheet(T.stylesheet())
    app.setWindowIcon(app_icon())
    zs = [c[0] for c in Z_CHOICES]
    z = min(zs, key=lambda v: abs(math.log10(v) - math.log10(z)))
    w = MainWindow(mass=max(0.1, min(100.0, mass)), z=z)
    w.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
