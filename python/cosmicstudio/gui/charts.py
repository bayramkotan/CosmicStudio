"""History of the star and the profile of its interior."""
from __future__ import annotations

import math
from typing import Callable, List, Optional

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

import cosmicstudio as cs

from . import theme as T
from .i18n import fixed, num, tr
from .util import blackbody


class History(QWidget):
    """Luminosity, radius, temperature and mass on the same axis as the ribbon."""

    scrubbed = Signal(float)

    ROWS = [("Luminosity", lambda s: s.luminosity, "L☉"), ("Radius", lambda s: s.radius, "R☉"),
            ("Surface temperature", lambda s: s.teff, "K"), ("Mass and core mass", lambda s: s.mass, "M☉")]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(300)
        self.setCursor(Qt.PointingHandCursor)
        self.track: Optional[cs.Track] = None
        self.pos = 0.0
        self._x: List[float] = []
        self._find: Callable[[float], float] = lambda u: 0.0
        self._n = 0

    def set_track(self, t: cs.Track, x: List[float], find: Callable[[float], float]) -> None:
        """`x` maps every sample to 0 … 1, `find` is its inverse."""
        self.track = t
        # Stop where the star dies: remnants are off every one of these scales.
        self._n = next((e.index for e in t.events if e.to_kw >= 10), len(t.samples))
        end = x[self._n - 1] or 1.0
        self._x = [v / end for v in x[: self._n]]
        self._find = lambda u: find(u * end)
        self.update()

    def set_position(self, idx: float) -> None:
        self.pos = idx
        self.update()

    def paintEvent(self, _e):
        if not self.track or self._n < 2:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rows, w = len(self.ROWS), self.width()
        h = self.height() / rows
        sel = int(min(self.pos, self._n - 1))
        for k, (title, fn, unit) in enumerate(self.ROWS):
            log = unit != "M☉"
            area = QRectF(2, k * h + 26, w - 4, h - 38)
            ss = self.track.samples[: self._n]
            lines = [[fn(s) for s in ss]] + ([[s.core_mass for s in ss]] if not log else [])
            f = (lambda v: math.log10(max(v, 1e-6))) if log else (lambda v: v)
            vals = [f(v) for line in lines for v in line]
            lo, hi = min(vals), max(vals)
            hi = hi if hi - lo > 1e-9 else lo + 1

            def at(i, v):
                return QPointF(area.left() + area.width() * self._x[i], area.bottom() - (f(v) - lo) / (hi - lo) * area.height())

            p.setPen(QPen(QColor(T.LINE), 1))
            p.drawLine(area.bottomLeft(), area.bottomRight())
            for j, line in enumerate(lines):
                if unit == "K":  # the temperature curve wears the colour it describes
                    for i in range(1, len(line)):
                        p.setPen(QPen(QColor(*blackbody(line[i])), 2.2))
                        p.drawLine(at(i - 1, line[i - 1]), at(i, line[i]))
                    continue
                path = QPainterPath(at(0, line[0]))
                for i in range(1, len(line)):
                    path.lineTo(at(i, line[i]))
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(T.light() if j else QColor(T.TEXT_2), 2))
                p.drawPath(path)
            x = area.left() + area.width() * self._x[sel]
            p.setPen(QPen(T.qc("#ffffff", 0.45), 1))
            p.drawLine(QPointF(x, area.top()), QPointF(x, area.bottom()))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#ffffff"))
            p.drawEllipse(at(sel, lines[0][sel]), 3.4, 3.4)
            p.setFont(T.font(10))
            p.setPen(QColor(T.TEXT_2))
            p.drawText(QPointF(2, k * h + 16), tr(title))
            text = f"{num(lines[0][sel])} {unit}"
            if len(lines) > 1:
                text = f"{fixed(lines[0][sel], 2)} / {fixed(lines[1][sel], 2)} {unit}"
            p.setFont(T.font(11, 600))
            p.setPen(QColor(T.TEXT))
            p.drawText(QRectF(0, k * h, w - 4, 22), Qt.AlignRight | Qt.AlignVCenter, text)

    def mousePressEvent(self, e):
        if self.track:
            self.scrubbed.emit(self._find(max(0.0, min(1.0, (e.position().x() - 2) / max(1, self.width() - 4)))))

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.LeftButton:
            self.mousePressEvent(e)


class ProfileChart(QWidget):
    """Profiles from the centre (left) to the surface, each relative to its own maximum."""

    SERIES = [("fusion rate", "epsilon", "#ff6b5e"), ("pressure", "pressure", "#c79bff"), ("density", "rho", "#5cc8ff"),
              ("temperature", "temperature", "#ffc061"), ("enclosed mass", "m", "#eef1f6")]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(260)
        self.profile: Optional[cs.Profile] = None

    def set_profile(self, prof: Optional[cs.Profile]) -> None:
        self.profile = prof
        self.update()

    def paintEvent(self, _e):
        if self.profile is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        a = QRectF(30, 8, self.width() - 40, self.height() - 76)
        p.setFont(T.font(9))
        for k in range(5):
            y = a.bottom() - a.height() * k / 4
            p.setPen(QPen(QColor(T.LINE), 1))
            p.drawLine(QPointF(a.left(), y), QPointF(a.right(), y))
            p.setPen(QColor(T.TEXT_3))
            p.drawText(QRectF(0, y - 9, 24, 18), Qt.AlignRight | Qt.AlignVCenter, num(k / 4, 2))
            p.drawText(QRectF(a.left() + a.width() * k / 4 - 25, a.bottom() + 3, 34 if k == 4 else 50, 18),
                       Qt.AlignRight if k == 4 else Qt.AlignCenter, "r/R" if k == 4 else num(k / 4, 2))
        lx, ly = 2.0, a.bottom() + 40
        for name, key, colour in self.SERIES:
            ys = getattr(self.profile, key)
            top = max(ys)
            if top <= 0:
                continue
            path = QPainterPath()
            for i, (r, v) in enumerate(zip(self.profile.r, ys)):
                q = QPointF(a.left() + a.width() * r, a.bottom() - a.height() * v / top)
                path.moveTo(q) if i == 0 else path.lineTo(q)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(colour), 2.2, Qt.DashLine if key == "m" else Qt.SolidLine))
            p.drawPath(path)
            p.setFont(T.font(9.5))
            tw = p.fontMetrics().horizontalAdvance(tr(name))
            if lx + tw + 30 > self.width():
                lx, ly = 2.0, ly + 18
            p.drawLine(QPointF(lx, ly - 4), QPointF(lx + 14, ly - 4))
            p.setPen(QColor(T.TEXT_2))
            p.drawText(QPointF(lx + 19, ly), tr(name))
            lx += tw + 34
