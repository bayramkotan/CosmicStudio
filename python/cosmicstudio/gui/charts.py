"""Timeline scrubber, small-multiple history charts and the interior profile chart."""
from __future__ import annotations

import math
from typing import Callable, List, Optional, Sequence, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

import cosmicstudio as cs

from . import theme as T
from .util import fmt_dur, fmt_num


class Timeline(QWidget):
    """Phase strip: one segment per phase, scaled by integration steps so short phases stay visible."""

    scrubbed = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(64)
        self.setMouseTracking(True)
        self.track: Optional[cs.Track] = None
        self.pos = 0.0
        self._hover_x: Optional[float] = None

    def set_track(self, t: cs.Track) -> None:
        self.track = t
        self.update()

    def set_position(self, idx: float) -> None:
        self.pos = idx
        self.update()

    def _bar(self) -> QRectF:
        return QRectF(8, 22, self.width() - 16, 14)

    def _x(self, idx: float) -> float:
        b = self._bar()
        n = max(1, len(self.track.samples) - 1) if self.track else 1
        return b.left() + b.width() * idx / n

    def _idx(self, x: float) -> float:
        b = self._bar()
        n = max(1, len(self.track.samples) - 1) if self.track else 1
        return max(0.0, min(float(n), (x - b.left()) / b.width() * n))

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.track is None:
            p.end()
            return
        b = self._bar()
        for ph in self.track.phases:
            x0, x1 = self._x(ph.start_index), self._x(max(ph.end_index, ph.start_index + 1))
            col = QColor(cs.phase_info(ph.kw).color)
            done = ph.start_index <= self.pos
            col.setAlphaF(0.95 if done else 0.35)
            r = QRectF(x0 + 1, b.top(), max(2.0, x1 - x0 - 2), b.height())
            path = QPainterPath()
            path.addRoundedRect(r, 3, 3)
            p.fillPath(path, col)
            if r.width() > 30:
                p.setFont(T.font(7.5, 700, spacing=0.6))
                p.setPen(QColor(T.TEXT if done else T.TEXT_3))
                p.drawText(QRectF(r.left(), 4, r.width(), 16), Qt.AlignLeft | Qt.AlignVCenter, " " + ph.code)
            if r.width() > 52:
                p.setFont(T.font(7.5, 500, mono=True))
                p.setPen(QColor(T.TEXT_3))
                p.drawText(QRectF(r.left(), b.bottom() + 3, r.width(), 16), Qt.AlignLeft | Qt.AlignVCenter,
                           " " + fmt_dur(ph.duration))
        x = self._x(self.pos)
        p.setPen(QPen(QColor(T.TEXT), 2))
        p.drawLine(QPointF(x, b.top() - 6), QPointF(x, b.bottom() + 6))
        p.setBrush(QColor(T.TEXT))
        p.setPen(QPen(QColor(T.INK), 2))
        p.drawEllipse(QPointF(x, b.top() - 6), 5, 5)
        p.end()

    def mousePressEvent(self, e):
        self.scrubbed.emit(self._idx(e.position().x()))

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.LeftButton:
            self.scrubbed.emit(self._idx(e.position().x()))


class History(QWidget):
    """Small multiples of L, R, Teff and mass against the step index, with a shared playhead."""

    scrubbed = Signal(float)

    ROWS: List[Tuple[str, Callable[[cs.Sample], float], bool, str]] = [
        ("LUMINOSITY", lambda s: s.luminosity, True, "L☉"),
        ("RADIUS", lambda s: s.radius, True, "R☉"),
        ("SURFACE TEMPERATURE", lambda s: s.teff, True, "K"),
        ("MASS · CORE MASS", lambda s: s.mass, False, "M☉"),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(220)
        self.track: Optional[cs.Track] = None
        self.pos = 0.0
        self.setMouseTracking(True)

    def set_track(self, t: cs.Track) -> None:
        self.track = t
        self.update()

    def set_position(self, idx: float) -> None:
        self.pos = idx
        self.update()

    def _burning(self) -> int:
        """Index up to which the star is still a star (remnant cooling is cut to keep the scale useful)."""
        if self.track is None:
            return 0
        for e in self.track.events:
            if e.to_kw >= 10:
                return min(len(self.track.samples) - 1, e.index + 2)
        return len(self.track.samples) - 1

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.track is None:
            p.end()
            return
        n = self._burning()
        rows = len(self.ROWS)
        gap = 10
        h = (self.height() - gap * (rows - 1)) / rows
        w = self.width()
        left, right = 4, 72
        sel = min(int(self.pos), n)
        for k, (title, fn, logy, unit) in enumerate(self.ROWS):
            top = k * (h + gap)
            area = QRectF(left, top + 14, w - left - right, h - 16)
            vals = [fn(s) for s in self.track.samples[: n + 1]]
            if title.startswith("MASS"):
                vals2 = [s.core_mass for s in self.track.samples[: n + 1]]
            else:
                vals2 = None
            tv = (lambda v: math.log10(max(v, 1e-9))) if logy else (lambda v: v)
            ys = [tv(v) for v in vals] + ([tv(v) for v in vals2] if vals2 else [])
            lo, hi = min(ys), max(ys)
            if hi - lo < 1e-9:
                hi, lo = hi + 0.5, lo - 0.5
            pad = (hi - lo) * 0.08
            lo, hi = lo - pad, hi + pad

            def pt(i, v):
                x = area.left() + area.width() * i / max(1, n)
                y = area.bottom() - (tv(v) - lo) / (hi - lo) * area.height()
                return QPointF(x, y)

            p.setFont(T.font(7, 700, spacing=1.0))
            p.setPen(QColor(T.TEXT_3))
            p.drawText(QPointF(left, top + 10), title)
            p.setPen(QPen(QColor(T.LINE), 1))
            p.drawLine(QPointF(area.left(), area.bottom()), QPointF(area.right(), area.bottom()))
            for series, col, width in ([(vals, T.TEXT_2, 1.4)] + ([(vals2, T.ACCENT, 1.4)] if vals2 else [])):
                path = QPainterPath(pt(0, series[0]))
                for i in range(1, len(series)):
                    path.lineTo(pt(i, series[i]))
                p.setPen(QPen(T.qc(col, 0.85), width))
                p.setBrush(Qt.NoBrush)
                p.drawPath(path)
            x = area.left() + area.width() * min(self.pos, n) / max(1, n)
            p.setPen(QPen(T.qc(T.TEXT, 0.35), 1))
            p.drawLine(QPointF(x, area.top()), QPointF(x, area.bottom()))
            cur = vals[sel]
            q = pt(sel, cur)
            p.setBrush(QColor(T.TEXT))
            p.setPen(Qt.NoPen)
            p.drawEllipse(q, 2.8, 2.8)
            p.setFont(T.font(8.5, 600, mono=True))
            p.setPen(QColor(T.TEXT))
            txt = fmt_num(cur) if unit != "K" else f"{cur:,.0f}".replace(",", " ")
            p.drawText(QRectF(w - right + 6, area.top(), right - 6, 16), Qt.AlignLeft, txt)
            p.setFont(T.font(7.5, 500))
            p.setPen(QColor(T.TEXT_3))
            p.drawText(QRectF(w - right + 6, area.top() + 15, right - 6, 14), Qt.AlignLeft, unit)
            if vals2:
                p.setFont(T.font(8, 600, mono=True))
                p.setPen(QColor(T.ACCENT))
                p.drawText(QRectF(w - right + 6, area.top() + 29, right - 6, 14), Qt.AlignLeft,
                           f"{vals2[sel]:.3f}")
        p.end()

    def mousePressEvent(self, e):
        n = self._burning()
        x = e.position().x()
        w = self.width() - 76
        self.scrubbed.emit(max(0.0, min(float(n), (x - 4) / max(1, w) * n)))

    mouseMoveEvent = lambda self, e: self.mousePressEvent(e) if e.buttons() & Qt.LeftButton else None  # noqa: E731


class ProfileChart(QWidget):
    """Normalised interior profiles of a polytropic model."""

    SERIES = [("density ρ/ρc", "rho", "#7ee0ff"), ("temperature T/Tc", "temperature", "#ffb454"),
              ("pressure P/Pc", "pressure", "#c9a2ff"), ("enclosed mass m/M", "m", "#e6e9ef"),
              ("energy generation ε/εmax", "epsilon", "#ff7a6b")]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(220)
        self.profile: Optional[cs.Profile] = None
        self.note = ""

    def set_profile(self, prof: Optional[cs.Profile], note: str = "") -> None:
        self.profile = prof
        self.note = note
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        area = QRectF(34, 10, w - 46, h - 96)
        p.setPen(QPen(QColor(T.LINE), 1))
        for k in range(5):
            y = area.top() + area.height() * k / 4
            p.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
        p.setFont(T.font(7.5, 500, mono=True))
        p.setPen(QColor(T.TEXT_3))
        for k in range(5):
            y = area.top() + area.height() * k / 4
            p.drawText(QRectF(0, y - 7, 30, 14), Qt.AlignRight | Qt.AlignVCenter, f"{1 - k / 4:.2g}")
            x = area.left() + area.width() * k / 4
            p.drawText(QRectF(x - 20, area.bottom() + 4, 40, 14), Qt.AlignCenter, f"{k / 4:.2g}")
        p.drawText(QRectF(area.left(), area.bottom() + 18, area.width(), 14), Qt.AlignCenter, "r / R")
        pr = self.profile
        if pr is None:
            p.end()
            return
        for k, (label, key, col) in enumerate(self.SERIES):
            ys: Sequence[float] = getattr(pr, key)
            mx = max(ys) if key != "m" else 1.0
            if mx <= 0:
                continue
            path = QPainterPath()
            for i, (r, v) in enumerate(zip(pr.r, ys)):
                q = QPointF(area.left() + area.width() * r, area.bottom() - area.height() * v / mx)
                path.moveTo(q) if i == 0 else path.lineTo(q)
            p.setPen(QPen(QColor(col), 1.8 if key != "m" else 1.2, Qt.SolidLine if key != "m" else Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
            lx = 8 + (k % 2) * (w / 2)
            ly = area.bottom() + 40 + (k // 2) * 15
            p.setPen(QPen(QColor(col), 2))
            p.drawLine(QPointF(lx, ly - 4), QPointF(lx + 14, ly - 4))
            p.setFont(T.font(8, 500))
            p.setPen(QColor(T.TEXT_2))
            p.drawText(QPointF(lx + 20, ly), label)
        p.end()
