"""Hertzsprung–Russell diagram: every track is drawn in the star's own colours."""
from __future__ import annotations

import math
from typing import List, Optional, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import QWidget

import cosmicstudio as cs

from . import i18n
from . import theme as T
from .i18n import fixed, num, tr
from .util import blackbody

SUN = math.log10(5772.0)
SPECTRAL = [("O", 30000, 60000), ("B", 10000, 30000), ("A", 7500, 10000), ("F", 6000, 7500), ("G", 5200, 6000),
            ("K", 3700, 5200), ("M", 2000, 3700)]
TICKS = [200000, 100000, 50000, 30000, 20000, 10000, 7000, 5000, 4000, 3000, 2500]


def _plottable(s: cs.Sample) -> bool:
    # Neutron stars, black holes and empty remnants are far off any optical diagram.
    return s.kw <= 12 and s.luminosity > 0 and s.teff > 0


def _xy(s: cs.Sample) -> Tuple[float, float]:
    return math.log10(s.teff), math.log10(max(s.luminosity, 1e-9))


class HRDiagram(QWidget):
    scrubbed = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setMinimumSize(360, 300)
        self.track: Optional[cs.Track] = None
        self.pinned: List[Tuple[cs.Track, str]] = []
        self.pos = 0.0
        self.zams: List[Tuple[float, float]] = []
        self.xr, self.yr = (4.75, 3.40), (-4.5, 6.5)
        self.whole_life = False
        self._hover: Optional[int] = None
        self._drag: Optional[QPointF] = None
        self._base: Optional[QPixmap] = None

    def set_metallicity(self, z: float) -> None:
        pts, m = [], 0.1
        while m <= 100.0:
            s = cs.zams(m, z)
            pts.append((math.log10(s.teff), math.log10(s.luminosity)))
            m *= 1.12
        self.zams = pts
        self._redraw()

    def set_track(self, t: cs.Track) -> None:
        self.track = t
        self.fit()

    def set_pinned(self, pinned: List[Tuple[cs.Track, str]]) -> None:
        self.pinned = list(pinned)
        self.fit()

    def set_position(self, idx: float) -> None:
        self.pos = idx
        self.update()

    def set_whole_life(self, on: bool) -> None:
        self.whole_life = on
        self.fit()

    def _redraw(self) -> None:
        self._base = None
        self.update()

    def fit(self) -> None:
        xs, ys = [], []
        for t in [self.track] + [p[0] for p in self.pinned]:
            for s in t.samples if t else ():
                if _plottable(s) and s.luminosity > 1e-6 and (self.whole_life or s.kw <= 4 or (s.kw <= 6 and s.teff < 12000)):
                    x, y = _xy(s)
                    xs.append(x)
                    ys.append(y)
        if xs:
            x0, x1, y0, y1 = max(xs) + 0.06, min(xs) - 0.05, min(ys) - 0.6, max(ys) + 0.7
            if x0 - x1 < 0.6:
                m = (x0 + x1) / 2
                x0, x1 = m + 0.3, m - 0.3
            if y1 - y0 < 3.5:
                m = (y0 + y1) / 2
                y0, y1 = m - 1.75, m + 1.75
            self.xr, self.yr = (min(x0, 5.45), max(x1, 3.30)), (max(y0, -5.5), min(y1, 7.2))
        self._redraw()

    # ------------------------------------------------------------------ geometry
    def _plot(self) -> QRectF:
        return QRectF(64, 8, max(10, self.width() - 72), max(10, self.height() - 56))

    def _map(self, t: float, lum: float) -> QPointF:
        r = self._plot()
        return QPointF(r.left() + (self.xr[0] - t) / (self.xr[0] - self.xr[1]) * r.width(),
                       r.bottom() - (lum - self.yr[0]) / (self.yr[1] - self.yr[0]) * r.height())

    # ------------------------------------------------------------------ painting
    def resizeEvent(self, _e):
        self._base = None

    def paintEvent(self, _e):
        if self._base is None:
            dpr = self.devicePixelRatioF()
            pm = QPixmap(int(self.width() * dpr), int(self.height() * dpr))
            pm.setDevicePixelRatio(dpr)
            pm.fill(Qt.transparent)
            p = QPainter(pm)
            p.setRenderHint(QPainter.Antialiasing)
            self._paint_base(p)
            p.end()
            self._base = pm
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.drawPixmap(0, 0, self._base)
        if self.track:
            p.setClipRect(self._plot())
            self._draw_track(p, self.track, int(self.pos) + 1, 2.6, 1.0)
            self._draw_events(p)
            self._draw_now(p)
            p.setClipping(False)
            self._draw_hover(p)

    def _paint_base(self, p: QPainter) -> None:
        r = self._plot()
        p.setFont(T.font(9))
        for e in range(-6, 8):
            if self.yr[0] <= e <= self.yr[1]:
                y = self._map(4, e).y()
                p.setPen(QPen(QColor(T.LINE), 1))
                p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
                p.setPen(QColor(T.TEXT_3))
                text = f"{10 ** e:,}".replace(",", "\u202f") if e >= 0 else fixed(10.0 ** e, -e)
                p.drawText(QRectF(0, y - 9, r.left() - 8, 18), Qt.AlignRight | Qt.AlignVCenter, text)
        last = -1e9
        for t in TICKS:
            lt = math.log10(t)
            if not self.xr[1] <= lt <= self.xr[0]:
                continue
            x = self._map(lt, 0).x()
            if x - last < 48:
                continue
            last = x
            p.drawText(QRectF(x - 34, r.bottom() + 4, 68, 18), Qt.AlignCenter, f"{t:,}".replace(",", "\u202f"))
        p.setPen(QColor(T.TEXT_2))
        p.setFont(T.font(9.5))
        p.drawText(QRectF(r.left(), r.bottom() + 25, r.width(), 20), Qt.AlignCenter,
                   tr("Surface temperature (K), hotter to the left"))
        p.setClipRect(r)
        taken = None
        # Birth line, coloured by temperature.
        for a, b in zip(self.zams, self.zams[1:]):
            p.setPen(QPen(T.qc(QColor(*blackbody(10 ** a[0])), 0.30), 7, Qt.SolidLine, Qt.FlatCap))
            p.drawLine(self._map(*a), self._map(*b))
        inside = [q for q in self.zams if self.yr[0] + 0.4 < q[1] < self.yr[1] - 0.8 and self.xr[1] < q[0] < self.xr[0]]
        if inside:
            q = self._map(*inside[len(inside) * 2 // 3])
            p.setPen(QColor(T.TEXT_2))
            p.setFont(T.font(9))
            tw = p.fontMetrics().horizontalAdvance(tr("birth line"))
            taken = QPointF(q.x() - tw - 12, q.y() + 14)
            if taken.x() > r.left():
                p.drawText(taken, tr("birth line"))
        # Lines of equal size: L = 4πR²σT⁴.
        pen = QPen(T.qc(T.TEXT_3, 0.5), 1)
        pen.setDashPattern([2, 5])
        p.setFont(T.font(8.5))
        for rad in (0.001, 0.01, 0.1, 1, 10, 100, 1000):
            f = lambda t: 2 * math.log10(rad) + 4 * (t - SUN)  # noqa: E731,B023
            p.setPen(pen)
            p.drawLine(self._map(self.xr[0], f(self.xr[0])), self._map(self.xr[1], f(self.xr[1])))
            t = self.xr[0] - 0.02
            if self.yr[0] + 0.4 < f(t) < self.yr[1]:
                p.setPen(QColor(T.TEXT_3))
                q = self._map(t, f(t))
                if taken is None or q.x() + 60 < taken.x() or abs(q.y() - taken.y()) > 24:
                    p.drawText(QPointF(q.x() + 2, q.y() - 4), f"{num(rad)} R☉")
        for name, lo, hi in SPECTRAL:
            a, b = self._map(math.log10(hi), 0).x(), self._map(math.log10(lo), 0).x()
            a, b = max(a, r.left()), min(b, r.right())
            if b - a > 12:
                p.setPen(QColor(*blackbody(math.sqrt(lo * hi))))
                p.setFont(T.font(10, 600))
                p.drawText(QRectF(a, r.top(), b - a, 20), Qt.AlignCenter, name)
        for t, colour in self.pinned:
            self._draw_track(p, t, len(t.samples), 1.6, 0.9, colour)
            q = self._map(*_xy(t.samples[0]))
            p.setPen(QColor(colour))
            p.setFont(T.font(9.5, 600))
            p.drawText(QPointF(q.x() + 7, q.y() + 5), f"{num(t.initial_mass)} M☉")
        if self.track:
            self._draw_track(p, self.track, len(self.track.samples), 1.4, 0.42)

    def _draw_track(self, p: QPainter, t: cs.Track, upto: int, width: float, alpha: float, colour=None) -> None:
        path, last, key = None, None, None

        def flush():
            if path is not None:
                c = QColor(colour) if colour else QColor(*blackbody(key * 1000 if key < 10 else (key - 9) * 10000))
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(T.qc(c, alpha), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.drawPath(path)

        for s in t.samples[:upto]:
            if not _plottable(s):
                break
            q = self._map(*_xy(s))
            k = 0 if colour else (max(2, int(s.teff / 1000)) if s.teff < 10000 else 9 + min(4, int(s.teff / 10000)))
            if path is None or k != key:
                flush()
                path, key = QPainterPath(last or q), k
            if last is None or abs(q.x() - last.x()) + abs(q.y() - last.y()) > 0.7:
                path.lineTo(q)
                last = q
        flush()

    def _draw_events(self, p: QPainter) -> None:
        for e in self.track.events:
            s = self.track.samples[e.index]
            if _plottable(s):
                q = self._map(*_xy(s))
                p.setPen(QPen(QColor(T.TEXT if e.index <= self.pos else T.TEXT_3), 1.4))
                p.setBrush(QColor("#000000"))
                p.drawEllipse(q, 3.4, 3.4)

    def _draw_now(self, p: QPainter) -> None:
        s = self.track.samples[int(min(self.pos, len(self.track.samples) - 1))]
        if not _plottable(s):
            return
        q, c = self._map(*_xy(s)), QColor(*blackbody(s.teff))
        g = QRadialGradient(q, 26)
        g.setColorAt(0, T.qc(c, 0.7))
        g.setColorAt(1, T.qc(c, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(q, 26, 26)
        p.setBrush(c)
        p.setPen(QPen(QColor("#000000"), 2))
        p.drawEllipse(q, 7, 7)

    # ------------------------------------------------------------------ interaction
    def _nearest(self, pos: QPointF) -> Optional[int]:
        best, bi = 15.0 ** 2, None
        for i, s in enumerate(self.track.samples if self.track else ()):
            if _plottable(s):
                q = self._map(*_xy(s))
                d = (q.x() - pos.x()) ** 2 + (q.y() - pos.y()) ** 2
                if d < best:
                    best, bi = d, i
        return bi

    def wheelEvent(self, e):
        r, pos = self._plot(), e.position()
        k = 0.85 if e.angleDelta().y() > 0 else 1 / 0.85
        fx, fy = (pos.x() - r.left()) / r.width(), (r.bottom() - pos.y()) / r.height()
        x = self.xr[0] - fx * (self.xr[0] - self.xr[1])
        y = self.yr[0] + fy * (self.yr[1] - self.yr[0])
        w, h = (self.xr[0] - self.xr[1]) * k, (self.yr[1] - self.yr[0]) * k
        if 0.05 < w < 3 and 0.2 < h < 14:
            self.xr = (x + fx * w, x - (1 - fx) * w)
            self.yr = (y - fy * h, y + (1 - fy) * h)
            self._redraw()
        e.accept()

    def mouseDoubleClickEvent(self, _e):
        self.fit()

    def mousePressEvent(self, e):
        i = self._nearest(e.position())
        if i is not None:
            self.scrubbed.emit(i)
        else:
            self._drag = e.position()

    def mouseReleaseEvent(self, _e):
        self._drag = None

    def mouseMoveEvent(self, e):
        if self._drag is not None:
            r, d = self._plot(), e.position() - self._drag
            dx = d.x() / r.width() * (self.xr[0] - self.xr[1])
            dy = d.y() / r.height() * (self.yr[1] - self.yr[0])
            self.xr, self.yr = (self.xr[0] + dx, self.xr[1] + dx), (self.yr[0] + dy, self.yr[1] + dy)
            self._drag = e.position()
            self._redraw()
            return
        i = self._nearest(e.position())
        if i != self._hover:
            self._hover = i
            self.update()
        if e.buttons() & Qt.LeftButton and i is not None:
            self.scrubbed.emit(i)

    def leaveEvent(self, _e):
        self._hover = None
        self.update()

    def _draw_hover(self, p: QPainter) -> None:
        if self._hover is None or self._hover >= len(self.track.samples):
            return
        s = self.track.samples[self._hover]
        q = self._map(*_xy(s))
        lines = [i18n.phase_name(s.phase), i18n.span(s.t), f"{num(s.luminosity)} L☉", f"{num(s.radius)} R☉",
                 f"{num(s.teff)} K, {s.spectral_type}"]
        p.setFont(T.font(9.5, 600))
        fm = p.fontMetrics()
        w, h = max(fm.horizontalAdvance(t) for t in lines) + 22, len(lines) * 18 + 12
        x = q.x() + 14 if q.x() + 14 + w < self.width() else q.x() - w - 14
        y = max(4, min(self.height() - h - 4, q.y() - h / 2))
        p.setPen(QPen(QColor(T.LINE), 1))
        p.setBrush(QColor(T.RAISED))
        p.drawRoundedRect(QRectF(x, y, w, h), 4, 4)
        for n, t in enumerate(lines):
            p.setFont(T.font(9.5, 600 if n == 0 else 400))
            p.setPen(QColor(T.TEXT if n == 0 else T.TEXT_2))
            p.drawText(QPointF(x + 11, y + 21 + n * 18), t)
