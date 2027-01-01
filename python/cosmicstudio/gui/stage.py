"""The sky: a full-window stage on which the engine paints the star."""
from __future__ import annotations

import math
import time
from concurrent.futures import ThreadPoolExecutor
from typing import List, NamedTuple, Optional, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QWidget

import cosmicstudio as cs
from cosmicstudio import _core

from . import theme as T
from .i18n import tr

AU = 215.032  # R☉
NOVA_SECONDS = 9.0
NEBULA_SECONDS = 12.0


class Shell(NamedTuple):
    outer: float
    rgb: Tuple[float, float, float]
    convective: bool
    name: str


ENV = (0.95, 0.36, 0.14)
RAD = (1.0, 0.80, 0.42)
H_CORE = (1.0, 0.95, 0.80)
H_SHELL = (1.0, 0.30, 0.34)
HE = (0.98, 0.90, 0.62)
HE_BURN = (1.0, 0.98, 0.92)
HE_SHELL = (0.55, 0.95, 0.90)
CO = (0.62, 0.76, 1.0)


def shells(s: cs.Sample, initial_mass: float) -> Tuple[List[Shell], bool]:
    """Layers of the star from the surface inwards, and whether the core had to be enlarged."""
    kw = s.kw
    if kw > 9:
        return [], False
    depth = s.envelope_depth / s.radius if s.radius > 0 and s.envelope_mass > 1e-6 else 0.0
    if kw == 0:
        return [Shell(1.0, ENV, True, "fully convective star"), Shell(0.22, H_CORE, False, "hydrogen-burning core")], False
    if kw == 1:
        if initial_mass > 1.25:
            f = min(0.34, 0.16 + 0.10 * math.log10(initial_mass))
            return [Shell(1.0, RAD, False, "radiative zone"), Shell(f, H_CORE, True, "convective hydrogen-burning core")], False
        out = [Shell(1.0, RAD, False, "radiative zone"), Shell(0.24, H_CORE, False, "hydrogen-burning core")]
        if depth > 0.02:
            out[0] = Shell(max(0.30, 1 - depth), RAD, False, "radiative zone")
            out.insert(0, Shell(1.0, ENV, True, "convective envelope"))
        return out, False
    small = s.core_radius < 0.2 * s.radius
    if kw >= 7:
        if kw == 7:
            return [Shell(1.0, HE, False, "helium layer"), Shell(0.34, HE_BURN, True, "helium-burning core")], False
        return [Shell(1.0, HE, kw == 9, "helium layer"), Shell(0.30, HE_SHELL, False, "helium-burning shell"),
                Shell(0.25, CO, False, "carbon and oxygen core")], small
    out = []
    if depth > 0.05:
        out.append(Shell(1.0, ENV, True, "convective envelope"))
        inner = max(0.44, 1 - depth)
        if inner > 0.46:
            out.append(Shell(inner, RAD, False, "radiative zone"))
    else:
        out.append(Shell(1.0, RAD, False, "radiative zone"))
    out.append(Shell(0.36, H_SHELL, False, "hydrogen-burning shell"))
    if kw in (2, 3):
        out.append(Shell(0.31, HE, False, "helium core"))
    elif kw == 4:
        out += [Shell(0.31, HE, False, "helium layer"), Shell(0.18, HE_BURN, True, "helium-burning core")]
    else:
        out += [Shell(0.31, HE, False, "helium layer"), Shell(0.24, HE_SHELL, False, "helium-burning shell"),
                Shell(0.19, CO, False, "carbon and oxygen core")]
    return out, small


def size_on_stage(s: cs.Sample) -> float:
    """Radius as a fraction of the available half-height."""
    if s.kw == 14:
        return 0.15
    if s.kw >= 13:
        return 0.018
    if s.kw >= 10:
        return 0.034
    return _log_size(s.radius)


def _log_size(radius: float) -> float:
    f = (math.log10(max(radius, 0.01)) + 1) / (math.log10(1500.0) + 1)
    return max(0.06, 0.17 + 0.66 * min(1.05, f))


class Stage(QWidget):
    framed = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.s: Optional[cs.Sample] = None
        self.initial_mass = 1.0
        self.cut = False
        self.still = False
        self.left, self.right, self.top, self.bottom = 380, 250, 60, 150
        self._size = 0.3
        self._teff = 5772.0
        self._t0 = time.monotonic()
        self._clock = 0.0
        self._burst: Optional[float] = None  # start of the explosion / ejection
        self._born: Optional[float] = None
        self._img: Optional[QImage] = None
        self._rect = QRectF()
        self._sky: Optional[QPixmap] = None
        self._side = 520
        self.setFocusPolicy(Qt.ClickFocus)
        self._pool = ThreadPoolExecutor(1)
        self._busy = False
        self._serial = 0
        self._dirty = True
        self.framed.connect(self._show)
        self._timer = QTimer(self, interval=33)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    # ------------------------------------------------------------------ state
    def set_margins(self, left: int, top: int, right: int, bottom: int) -> None:
        self.left, self.top, self.right, self.bottom = left, top, right, bottom
        self._dirty = True
        self.update()

    def set_sample(self, s: cs.Sample, initial_mass: float, born: Optional[float]) -> None:
        jump = self.s is None or (s.kw >= 10) != (self.s.kw >= 10)
        self.s, self.initial_mass, self._born = s, initial_mass, born
        if s.kw < 10:
            self._burst = None
        if jump:
            self._size, self._teff = size_on_stage(s), s.teff
        self._dirty = True

    def burst(self) -> None:
        """Start the supernova or the ejection of a planetary nebula."""
        self._burst = time.monotonic()

    def set_cut(self, on: bool) -> None:
        self.cut = on
        self._dirty = True

    def centre(self) -> QPointF:
        return QPointF((self.left + self.width() - self.right) / 2, (self.top + self.height() - self.bottom) / 2)

    def reach(self) -> float:
        return max(60.0, min(self.width() - self.left - self.right, self.height() - self.top - self.bottom) / 2)

    # ------------------------------------------------------------------ frames
    def _tick(self) -> None:
        if not self.isVisible() or self.window().isMinimized() or self.s is None:
            return
        target = size_on_stage(self.s)
        k = 1.0 if self.still else 0.22
        moving = abs(target - self._size) > 1e-4
        self._size += (target - self._size) * k
        if self.s.teff > 0:
            self._teff = math.exp(math.log(max(self._teff, 500)) * (1 - k) + math.log(max(self.s.teff, 500)) * k)
        if self.still and not (self._dirty or moving or self._burst):
            return
        if not self._busy:
            self._busy = True
            self._dirty = False
            self._pool.submit(self._work, (*self._scene(), self._serial))

    def _work(self, job) -> None:
        kwargs, rect, serial = job
        t = time.perf_counter()
        try:
            data = _core.render(**kwargs)
        except Exception:  # pragma: no cover - a lost frame must not end the animation
            self._busy = False
            raise
        try:
            self.framed.emit((data, kwargs["width"], kwargs["height"], rect, time.perf_counter() - t, serial))
        except RuntimeError:
            pass  # the window closed while this frame was being drawn

    def _show(self, frame) -> None:
        data, w, h, rect, dt, serial = frame
        self._busy = False
        if serial != self._serial:
            return
        self._img = QImage(data, w, h, w * 4, QImage.Format_ARGB32_Premultiplied).copy()
        self._rect = rect
        # Trade sharpness for a steady frame rate on slower machines.
        if dt > 0.036:
            self._side = max(260, int(self._side * 0.92))
        elif dt < 0.022:
            self._side = min(1200, int(self._side * 1.04) + 1)
        self.update()

    def render_now(self, side: int = 900) -> None:
        """Draw the current state at once (pictures and tests)."""
        if self.s is None:
            return
        self._serial += 1
        self._size, self._teff = size_on_stage(self.s), self.s.teff
        self._side, keep = side, self._side
        kwargs, rect = self._scene()
        self._side = keep
        data = _core.render(**kwargs)
        self._img = QImage(data, kwargs["width"], kwargs["height"], kwargs["width"] * 4,
                           QImage.Format_ARGB32_Premultiplied).copy()
        self._rect = rect
        self.update()

    def _gas(self) -> Tuple[float, float, float]:
        """(nebula progress, supernova progress, brightness of the gas)."""
        s = self.s
        if s.kw < 11 or self._born is None:
            return -1.0, -1.0, 0.0
        since = max(0.0, s.t - self._born)
        gas = max(0.0, 1.0 - since / 0.1) if s.kw != 15 else 1.0
        if gas <= 0.0:
            return -1.0, -1.0, 0.0
        wall = 1e9 if self._burst is None else time.monotonic() - self._burst
        if s.kw in (11, 12):
            return min(1.0, wall / NEBULA_SECONDS), -1.0, gas
        return -1.0, min(1.0, wall / NOVA_SECONDS), gas * (0.8 if wall > 1e8 else 1.0)

    def _scene(self):
        s = self.s
        c, reach = self.centre(), self.reach()
        radius = max(3.0, self._size * reach)
        nebula, nova, gas = self._gas()
        if s.kw <= 9:
            half = min(max(radius * 1.9, radius + 120), reach * 1.9)
        elif s.kw == 14:
            half = reach * 1.15
        else:
            half = reach * 1.25
        rect = QRectF(c.x() - half, c.y() - half, 2 * half, 2 * half)
        dpr = self.devicePixelRatioF()
        side = max(64, min(self._side, int(2 * half * dpr)))
        k = side / (2 * half)
        if not self.still:
            self._clock = time.monotonic() - self._t0
        cool = max(0.0, min(1.0, (7200 - s.teff) / 3200))
        # Few, large cells on giants; many small ones on dwarfs.
        cells = max(3.2, 22.0 - 9.5 * max(0.0, math.log10(max(s.radius, 0.1)))) if s.kw <= 9 else 10.0
        layers = shells(s, self.initial_mass)[0] if self.cut else []
        kwargs = dict(
            width=side, height=side, cx=side / 2, cy=side / 2, radius=radius * k,
            body={10: 1, 11: 1, 12: 1, 13: 2, 14: 3, 15: 4}.get(s.kw, 0),
            teff=float(max(1200.0, min(45000.0, self._teff))), cells=cells, contrast=0.05 + 0.10 * cool + 0.07 * (s.radius > 20),
            spots=0.85 if s.kw == 0 else (0.1 if s.kw == 1 and s.teff < 6300 else 0.0),
            time=float(self._clock % 3600.0), layers=[(l.outer, *l.rgb, l.convective) for l in layers],
            nebula=nebula, nova=nova, gas=gas)
        return kwargs, rect

    # ------------------------------------------------------------------ painting
    def resizeEvent(self, _e):
        self._dirty = True

    def paintEvent(self, _e):
        p = QPainter(self)
        sky = self._sky
        if sky is None or sky.width() < self.width() or sky.height() < self.height():
            # Drawn once for the whole screen; a smaller window looks at the middle of it.
            full = self.screen().size().expandedTo(self.size())
            w, h = full.width(), full.height()
            data = _core.sky(w, h, 3)
            sky = self._sky = QPixmap.fromImage(QImage(data, w, h, w * 4, QImage.Format_ARGB32_Premultiplied))
        p.drawPixmap((self.width() - sky.width()) // 2, (self.height() - sky.height()) // 2, sky)
        if self._img is not None:
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawImage(self._rect, self._img)
        if self.s is not None:
            p.setRenderHint(QPainter.Antialiasing)
            self._references(p)

    def _references(self, p: QPainter) -> None:
        s, c, reach = self.s, self.centre(), self.reach()
        mine = self._size * reach
        if s.kw > 9:
            return
        rings = []
        if s.radius > 60:
            rings.append((_log_size(AU) * reach, tr("Earth's orbit")))
        elif not 0.8 < s.radius < 1.25:
            rings.append((_log_size(1.0) * reach, tr("the Sun")))
        p.setFont(T.font(9.5, 500))
        for r, text in rings:
            over = r < mine
            pen = QPen(QColor(0, 0, 0, 150) if over else T.qc(T.TEXT_2, 0.55), 1.2)
            pen.setDashPattern([4, 5])
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(c, r, r)
            tw = p.fontMetrics().horizontalAdvance(text)
            box = QRectF(c.x() - tw / 2 - 7, c.y() + r - 10, tw + 14, 20)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 150))
            p.drawRoundedRect(box, 3, 3)
            p.setPen(QColor(T.TEXT))
            p.drawText(box, Qt.AlignCenter, text)

    def closeEvent(self, e):
        self.stop()
        super().closeEvent(e)

    def stop(self) -> None:
        self._timer.stop()
        self._pool.shutdown(wait=True)
