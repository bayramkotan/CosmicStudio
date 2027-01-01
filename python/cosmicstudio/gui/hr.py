"""Hertzsprung–Russell diagram drawn with QPainter."""
from __future__ import annotations

import math
from typing import List, Optional, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

import cosmicstudio as cs

from . import theme as T
from .util import blackbody, fmt_age, fmt_num

SIGMA_LOG = math.log10(5772.0)
SPECTRAL = [("O", 30000, 60000), ("B", 10000, 30000), ("A", 7500, 10000), ("F", 6000, 7500), ("G", 5200, 6000),
            ("K", 3700, 5200), ("M", 2000, 3700)]


def _plottable(s: cs.Sample) -> bool:
    # Neutron stars, black holes and empty remnants are far off any optical H-R diagram.
    return s.kw <= 12 and s.luminosity > 0 and s.teff > 0


class HRDiagram(QWidget):
    """Interactive H-R diagram: the live track, pinned comparison tracks and the ZAMS."""

    scrubbed = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setMinimumSize(420, 320)
        self.track: Optional[cs.Track] = None
        self.color = T.ACCENT
        self.pinned: List[Tuple[cs.Track, str]] = []
        self.pos_index: float = 0.0
        self.zams_line: List[Tuple[float, float]] = []
        self.z = 0.02
        self.x_range = (4.75, 3.40)
        self.y_range = (-4.5, 6.5)
        self._hover: Optional[int] = None
        self.whole_life = False
        self._margin = (62, 22, 26, 46)  # left, top, right, bottom

    # ------------------------------------------------------------------ data
    def set_metallicity(self, z: float) -> None:
        self.z = z
        pts = []
        m = 0.1
        while m <= 100.0:
            zz = cs.zams(m, z)
            pts.append((math.log10(zz.teff), math.log10(zz.luminosity)))
            m *= 1.12
        self.zams_line = pts
        self.update()

    def set_track(self, track: cs.Track, color: str = T.ACCENT) -> None:
        self.track = track
        self.color = color
        self._fit()
        self.update()

    def set_pinned(self, pinned: List[Tuple[cs.Track, str]]) -> None:
        self.pinned = list(pinned)
        self._fit()
        self.update()

    def set_position(self, idx: float) -> None:
        self.pos_index = idx
        self.update()

    def _fit(self) -> None:
        xs, ys = [], []
        for tr in [self.track] + [p[0] for p in self.pinned]:
            if tr is None:
                continue
            for s in tr.samples:
                focus = self.whole_life or (s.kw <= 4 or (s.kw <= 6 and s.teff < 12000))
                if _plottable(s) and s.luminosity > 1e-6 and focus:
                    xs.append(math.log10(s.teff))
                    ys.append(math.log10(s.luminosity))
        if not xs:
            return
        x0, x1 = max(xs) + 0.06, min(xs) - 0.05
        if x0 - x1 < 0.6:
            mid = (x0 + x1) / 2
            x0, x1 = mid + 0.3, mid - 0.3
        y0, y1 = min(ys) - 0.6, max(ys) + 0.7
        if y1 - y0 < 3.5:
            mid = (y0 + y1) / 2
            y0, y1 = mid - 1.75, mid + 1.75
        self.x_range = (min(x0, 5.45), max(x1, 3.30))
        self.y_range = (max(y0, -5.5), min(y1, 7.2))

    def set_whole_life(self, on: bool) -> None:
        self.whole_life = on
        self._fit()
        self.update()

    # ------------------------------------------------------------------ geometry
    def _plot_rect(self) -> QRectF:
        l, t, r, b = self._margin
        return QRectF(l, t, max(10, self.width() - l - r), max(10, self.height() - t - b))

    def _map(self, logt: float, logl: float) -> QPointF:
        pr = self._plot_rect()
        x0, x1 = self.x_range
        y0, y1 = self.y_range
        x = pr.left() + (x0 - logt) / (x0 - x1) * pr.width()
        y = pr.bottom() - (logl - y0) / (y1 - y0) * pr.height()
        return QPointF(x, y)

    # ------------------------------------------------------------------ painting
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pr = self._plot_rect()
        p.fillRect(self.rect(), QColor(T.PANEL))
        p.setClipRect(pr.adjusted(-1, -1, 1, 1))
        self._draw_bands(p, pr)
        self._draw_grid(p, pr)
        self._draw_radius_lines(p, pr)
        self._draw_zams(p)
        for tr, col in self.pinned:
            self._draw_track(p, tr, col, thin=True)
        if self.track is not None:
            self._draw_track(p, self.track, self.color, thin=False)
            self._draw_current(p)
        p.setClipping(False)
        self._draw_axes(p, pr)
        self._draw_hover(p)
        p.end()

    def _draw_bands(self, p: QPainter, pr: QRectF) -> None:
        for letter, lo, hi in SPECTRAL:
            a = self._map(math.log10(hi), 0).x()
            b = self._map(math.log10(lo), 0).x()
            r, g, bl = blackbody((lo * hi) ** 0.5)
            c = QColor(r, g, bl)
            c.setAlphaF(0.045)
            p.fillRect(QRectF(a, pr.top(), b - a, pr.height()), c)
            if b - a > 14:
                c2 = QColor(r, g, bl)
                c2.setAlphaF(0.55)
                p.setPen(c2)
                p.setFont(T.font(8.5, 650, spacing=1.2))
                p.drawText(QRectF(a, pr.top() + 6, b - a, 16), Qt.AlignCenter, letter)

    def _draw_grid(self, p: QPainter, pr: QRectF) -> None:
        pen = QPen(T.qc(T.LINE_2, 0.55), 1)
        pen.setStyle(Qt.DotLine)
        p.setPen(pen)
        for e in range(-6, 8):
            if self.y_range[0] <= e <= self.y_range[1]:
                y = self._map(4, e).y()
                p.drawLine(QPointF(pr.left(), y), QPointF(pr.right(), y))
        for t in self._t_ticks():
            x = self._map(math.log10(t), 0).x()
            p.drawLine(QPointF(x, pr.top()), QPointF(x, pr.bottom()))

    def _t_ticks(self):
        ticks = [200000, 100000, 50000, 30000, 20000, 10000, 7000, 5000, 4000, 3000, 2500]
        return [t for t in ticks if self.x_range[1] <= math.log10(t) <= self.x_range[0]]

    def _draw_radius_lines(self, p: QPainter, pr: QRectF) -> None:
        # L = 4πR²σT⁴  →  log L = 2 log R + 4 (log T − log T☉)
        pen = QPen(T.qc(T.TEXT_3, 0.35), 1)
        pen.setStyle(Qt.DashLine)
        p.setFont(T.font(7.5, 500))
        for rr in [0.001, 0.01, 0.1, 1, 10, 100, 1000]:
            lr = math.log10(rr)
            a = (self.x_range[0], 2 * lr + 4 * (self.x_range[0] - SIGMA_LOG))
            b = (self.x_range[1], 2 * lr + 4 * (self.x_range[1] - SIGMA_LOG))
            pa, pb = self._map(*a), self._map(*b)
            p.setPen(pen)
            p.drawLine(pa, pb)
            # label where the line leaves the top or right edge
            lt = self.x_range[1] + 0.05
            ll = 2 * lr + 4 * (lt - SIGMA_LOG)
            if self.y_range[0] + 0.3 < ll < self.y_range[1] - 0.2:
                q = self._map(lt, ll)
                p.setPen(T.qc(T.TEXT_3, 0.75))
                lab = f"{rr:g} R☉"
                p.drawText(QPointF(q.x() - 44, q.y() - 4), lab)

    def _draw_zams(self, p: QPainter) -> None:
        if not self.zams_line:
            return
        path = QPainterPath(self._map(*self.zams_line[0]))
        for pt in self.zams_line[1:]:
            path.lineTo(self._map(*pt))
        p.setPen(QPen(T.qc(T.TEXT_2, 0.28), 6, Qt.SolidLine, Qt.RoundCap))
        p.drawPath(path)
        p.setPen(QPen(T.qc(T.TEXT_2, 0.5), 1.2))
        p.drawPath(path)
        lab = self._map(*self.zams_line[len(self.zams_line) * 4 // 5])
        p.setFont(T.font(8, 600, spacing=1.0))
        p.setPen(T.qc(T.TEXT_2, 0.8))
        p.drawText(QPointF(lab.x() + 10, lab.y() + 14), "ZAMS")

    def _segments(self, tr: cs.Track):
        seg, cur = [], []
        last_kw = None
        for i, s in enumerate(tr.samples):
            if not _plottable(s):
                if cur:
                    seg.append((last_kw, cur))
                cur, last_kw = [], None
                continue
            if last_kw is not None and s.kw != last_kw:
                seg.append((last_kw, cur + [(i, s)]))
                cur = [(i, s)]
            else:
                cur.append((i, s))
            last_kw = s.kw
        if cur:
            seg.append((last_kw, cur))
        return seg

    def _draw_track(self, p: QPainter, tr: cs.Track, col: str, thin: bool) -> None:
        upto = self.pos_index if not thin else len(tr.samples)
        p.setBrush(Qt.NoBrush)
        for kw, pts in self._segments(tr):
            if len(pts) < 2:
                continue
            phase_col = cs.phase_info(kw).color
            path_done, path_todo = QPainterPath(), QPainterPath()
            started_d = started_t = False
            for i, s in pts:
                q = self._map(math.log10(s.teff), math.log10(max(s.luminosity, 1e-9)))
                if i <= upto:
                    if not started_d:
                        path_done.moveTo(q)
                        started_d = True
                    else:
                        path_done.lineTo(q)
                if i >= math.floor(upto):
                    if not started_t:
                        path_todo.moveTo(q)
                        started_t = True
                    else:
                        path_todo.lineTo(q)
            if thin:
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(T.qc(col, 0.85), 1.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.drawPath(path_done)
                continue
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(T.qc(phase_col, 0.22), 3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPath(path_todo)
            p.setPen(QPen(T.qc(phase_col, 0.20), 7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPath(path_done)
            p.setPen(QPen(QColor(phase_col), 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPath(path_done)
        if thin:
            s0 = tr.samples[0]
            q = self._map(math.log10(s0.teff), math.log10(s0.luminosity))
            p.setBrush(QColor(col))
            p.setPen(Qt.NoPen)
            p.drawEllipse(q, 3.2, 3.2)
            p.setPen(T.qc(col, 0.95))
            p.setFont(T.font(8, 600, mono=True))
            p.drawText(QPointF(q.x() + 7, q.y() + 4), f"{tr.initial_mass:g} M☉")
        else:
            # milestone markers
            p.setFont(T.font(7.5, 700, mono=True))
            for n, e in enumerate(tr.events, 1):
                s = tr.samples[e.index]
                if not _plottable(s):
                    continue
                q = self._map(math.log10(s.teff), math.log10(max(s.luminosity, 1e-9)))
                done = e.index <= self.pos_index
                p.setPen(QPen(T.qc(T.TEXT, 0.9 if done else 0.35), 1.2))
                p.setBrush(QColor(T.PANEL))
                p.drawEllipse(q, 7.5, 7.5)
                p.drawText(QRectF(q.x() - 8, q.y() - 8, 16, 16), Qt.AlignCenter, str(n))

    def _current_sample(self) -> Optional[cs.Sample]:
        if self.track is None:
            return None
        i = int(math.floor(self.pos_index))
        i = max(0, min(len(self.track.samples) - 1, i))
        a = self.track.samples[i]
        if i + 1 < len(self.track.samples):
            b = self.track.samples[i + 1]
            f = self.pos_index - i
            if a.kw == b.kw and 0 < f < 1:
                return self.track.at(a.t + f * (b.t - a.t))
        return a

    def _draw_current(self, p: QPainter) -> None:
        s = self._current_sample()
        if s is None or not _plottable(s):
            return
        q = self._map(math.log10(s.teff), math.log10(max(s.luminosity, 1e-9)))
        r, g, b = blackbody(s.teff)
        halo = QRadialGradient(q, 30)
        halo.setColorAt(0, QColor(r, g, b, 150))
        halo.setColorAt(1, QColor(r, g, b, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(halo)
        p.drawEllipse(q, 30, 30)
        p.setBrush(QColor(r, g, b))
        p.setPen(QPen(QColor(T.INK), 2))
        p.drawEllipse(q, 6.5, 6.5)

    def _draw_axes(self, p: QPainter, pr: QRectF) -> None:
        p.setPen(QPen(QColor(T.LINE_2), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(pr, 2, 2)
        p.setFont(T.font(8, 500, mono=True))
        p.setPen(QColor(T.TEXT_3))
        sup = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")
        for e in range(-6, 8):
            if self.y_range[0] <= e <= self.y_range[1]:
                y = self._map(4, e).y()
                lab = "1" if e == 0 else ("10" if e == 1 else "10" + str(e).translate(sup))
                p.drawText(QRectF(0, y - 8, pr.left() - 8, 16), Qt.AlignRight | Qt.AlignVCenter, lab)
        last = -1e9
        for t in self._t_ticks():
            lt = math.log10(t)
            x = self._map(lt, 0).x()
            if x - last < 46:
                continue
            last = x
            lab = f"{t // 1000:g}k" if t >= 10000 else f"{t:,}".replace(",", " ")
            p.drawText(QRectF(x - 30, pr.bottom() + 6, 60, 16), Qt.AlignCenter, lab)
        p.setFont(T.font(8, 650, spacing=1.2))
        p.setPen(QColor(T.TEXT_2))
        p.drawText(QRectF(pr.left(), pr.bottom() + 24, pr.width(), 18), Qt.AlignCenter,
                   "EFFECTIVE TEMPERATURE  (K)   ←  hotter")
        p.save()
        p.translate(14, pr.center().y())
        p.rotate(-90)
        p.drawText(QRectF(-pr.height() / 2, -8, pr.height(), 18), Qt.AlignCenter, "LUMINOSITY  (L☉)")
        p.restore()

    # ------------------------------------------------------------------ interaction
    def _nearest(self, pos: QPointF) -> Optional[int]:
        if self.track is None:
            return None
        best, bi = 18.0 ** 2, None
        for i, s in enumerate(self.track.samples):
            if not _plottable(s):
                continue
            q = self._map(math.log10(s.teff), math.log10(max(s.luminosity, 1e-9)))
            d = (q.x() - pos.x()) ** 2 + (q.y() - pos.y()) ** 2
            if d < best:
                best, bi = d, i
        return bi

    def mouseMoveEvent(self, e):
        i = self._nearest(e.position())
        if i != self._hover:
            self._hover = i
            self.update()
        if e.buttons() & Qt.LeftButton and i is not None:
            self.scrubbed.emit(i)

    def mousePressEvent(self, e):
        i = self._nearest(e.position())
        if i is not None:
            self.scrubbed.emit(i)

    def leaveEvent(self, _e):
        self._hover = None
        self.update()

    def _draw_hover(self, p: QPainter) -> None:
        if self._hover is None or self.track is None:
            return
        s = self.track.samples[self._hover]
        q = self._map(math.log10(s.teff), math.log10(max(s.luminosity, 1e-9)))
        p.setPen(QPen(QColor(T.TEXT), 1.2))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(q, 9, 9)
        lines = [
            (s.phase.name, T.TEXT),
            (f"age {fmt_age(s.t)}", T.TEXT_2),
            (f"L {fmt_num(s.luminosity)} L☉   R {fmt_num(s.radius)} R☉", T.TEXT_2),
            (f"T {s.teff:,.0f} K · {s.spectral_type}".replace(",", " "), T.TEXT_2),
        ]
        p.setFont(T.font(8.5, 500))
        fm = p.fontMetrics()
        w = max(fm.horizontalAdvance(t) for t, _ in lines) + 20
        h = len(lines) * 17 + 12
        x = q.x() + 14
        y = q.y() - h - 8
        if x + w > self.width() - 8:
            x = q.x() - w - 14
        if y < 6:
            y = q.y() + 14
        box = QRectF(x, y, w, h)
        p.setPen(QPen(QColor(T.LINE_2), 1))
        p.setBrush(T.qc(T.PANEL_2, 0.96))
        p.drawRoundedRect(box, 8, 8)
        for n, (t, c) in enumerate(lines):
            p.setPen(QColor(c))
            p.setFont(T.font(8.5, 650 if n == 0 else 500))
            p.drawText(QPointF(x + 10, y + 20 + n * 17), t)
