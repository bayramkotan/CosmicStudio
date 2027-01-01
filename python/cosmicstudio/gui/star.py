"""The star itself: a to-scale-on-a-log-axis portrait with a cut-away interior."""
from __future__ import annotations

import math
import random
from typing import Optional

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QConicalGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

import cosmicstudio as cs

from . import theme as T
from .util import blackbody, fmt_num

AU_RSUN = 215.032


def _r_to_frac(r: float) -> float:
    """Map a radius in R☉ onto 0…1 of the available disk size (logarithmic)."""
    lo, hi = math.log10(0.004), math.log10(2500.0)
    v = (math.log10(max(r, 1e-6)) - lo) / (hi - lo)
    return max(0.0, min(1.0, v))


class StarView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(260, 230)
        self.s: Optional[cs.Sample] = None
        self.initial_mass = 1.0
        self.remnant_born: Optional[float] = None
        self.angle = 0.0
        self.flash = 0.0
        rnd = random.Random(7)
        self.stars = [(rnd.random(), rnd.random(), rnd.random() ** 3) for _ in range(140)]
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)

    def set_sample(self, s: cs.Sample, initial_mass: float, remnant_born: Optional[float]) -> None:
        self.s = s
        self.initial_mass = initial_mass
        self.remnant_born = remnant_born
        self.update()

    def supernova(self) -> None:
        self.flash = 1.0

    def _tick(self) -> None:
        busy = False
        if self.s is not None and self.s.kw == 13:
            self.angle = (self.angle + 9.0) % 360
            busy = True
        if self.flash > 0:
            self.flash = max(0.0, self.flash - 0.025)
            busy = True
        if busy:
            self.update()

    # ------------------------------------------------------------------ painting
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(T.PANEL))
        w, h = self.width(), self.height()
        for x, y, b in self.stars:
            p.setPen(Qt.NoPen)
            p.setBrush(T.qc("#cfd8ff", 0.10 + 0.5 * b))
            p.drawEllipse(QPointF(x * w, y * h), 0.6 + 0.9 * b, 0.6 + 0.9 * b)
        if self.s is None:
            p.end()
            return
        s = self.s
        cx, cy = w * 0.5, h * 0.50
        rmax = min(w, h) * 0.42
        c = QPointF(cx, cy)

        # reference rings: the Sun and Earth's orbit at the same (log) scale
        p.setBrush(Qt.NoBrush)
        pen = QPen(T.qc(T.TEXT_3, 0.55), 1)
        pen.setStyle(Qt.DashLine)
        p.setPen(pen)
        rs = max(2.0, rmax * _r_to_frac(1.0))
        p.drawEllipse(c, rs, rs)
        p.setFont(T.font(7.5, 600, spacing=0.8))
        p.setPen(T.qc(T.TEXT_3, 0.9))
        if s.kw > 9 or rmax * _r_to_frac(s.radius) < rs * 0.85:
            p.drawText(QPointF(cx - rs * 0.707 - 30, cy - rs * 0.707 - 4), "SUN")
        if s.radius > 40:
            ra = rmax * _r_to_frac(AU_RSUN)
            pen2 = QPen(T.qc(T.ICE, 0.35), 1)
            pen2.setStyle(Qt.DotLine)
            p.setPen(pen2)
            p.drawEllipse(c, ra, ra)
            p.setPen(T.qc(T.ICE, 0.7))
            p.drawText(QRectF(cx - 80, cy - ra - 16, 160, 14), Qt.AlignCenter, "EARTH'S ORBIT")

        kw = s.kw
        if kw <= 9:
            self._draw_star(p, c, rmax, s)
        elif kw <= 12:
            self._draw_white_dwarf(p, c, rmax, s)
        elif kw == 13:
            self._draw_neutron_star(p, c)
        elif kw == 14:
            self._draw_black_hole(p, c, s)
        if self.flash > 0:
            g = QRadialGradient(c, rmax * (1.6 - self.flash))
            g.setColorAt(0, QColor(255, 250, 235, int(255 * self.flash)))
            g.setColorAt(0.4, QColor(255, 200, 140, int(170 * self.flash)))
            g.setColorAt(1, QColor(255, 120, 60, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawEllipse(c, rmax * 1.6, rmax * 1.6)

        # caption
        p.setFont(T.font(8, 600, mono=True))
        p.setPen(QColor(T.TEXT_2))
        cap = f"R = {fmt_num(s.radius)} R☉"
        if s.radius > 20:
            cap += f"  ·  {s.radius / AU_RSUN:.2f} AU"
        elif 10 <= kw <= 14:
            cap = f"R ≈ {s.radius * 695700:,.0f} km".replace(",", " ")
        p.drawText(QRectF(0, h - 24, w, 18), Qt.AlignCenter, cap)
        p.setFont(T.font(7, 600, spacing=1.0))
        p.setPen(QColor(T.TEXT_3))
        p.drawText(QRectF(10, 8, w - 20, 14), Qt.AlignRight, "SIZE ON A LOG SCALE")
        p.end()

    def _draw_star(self, p: QPainter, c: QPointF, rmax: float, s: cs.Sample) -> None:
        rpx = max(3.0, rmax * _r_to_frac(s.radius))
        r, g, b = blackbody(s.teff)
        col = QColor(r, g, b)
        # corona
        halo = QRadialGradient(c, rpx * 1.9)
        halo.setColorAt(0.45, QColor(r, g, b, 70))
        halo.setColorAt(1.0, QColor(r, g, b, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(halo)
        p.drawEllipse(c, rpx * 1.9, rpx * 1.9)
        # limb-darkened photosphere
        disk = QRadialGradient(c, rpx)
        disk.setColorAt(0.0, col.lighter(135))
        disk.setColorAt(0.72, col)
        disk.setColorAt(1.0, col.darker(170))
        p.setBrush(disk)
        p.drawEllipse(c, rpx, rpx)
        if rpx < 26:
            return

        # ---- cut-away wedge (upper-right quadrant)
        start, span = -10.0, 100.0  # degrees, Qt angles are counter-clockwise from 3 o'clock
        wedge = QPainterPath(c)
        wedge.arcTo(QRectF(c.x() - rpx, c.y() - rpx, 2 * rpx, 2 * rpx), start, span)
        wedge.closeSubpath()
        p.save()
        p.setClipPath(wedge)
        p.fillRect(self.rect(), QColor(T.INK))

        kw = s.kw
        m0 = self.initial_mass
        env_depth = min(1.0, max(0.0, s.envelope_depth / max(s.radius, 1e-9))) if s.envelope_mass > 1e-6 else 0.0
        conv_inner = 1.0 - env_depth  # fraction of R where the convective envelope starts
        core_frac = s.core_radius / s.radius if s.radius > 0 else 0.0
        exaggerated = False
        if kw >= 2 and core_frac < 0.07:
            core_frac, exaggerated = 0.07, True
        conv_core = 0.0
        if kw == 1 and m0 > 1.25:
            conv_core = min(0.28, 0.12 + 0.09 * math.log10(m0))
        if kw == 0:
            conv_inner = 0.0

        def ring(fr_out: float, fr_in: float, color: QColor, convective: bool):
            ro, ri = rpx * fr_out, rpx * fr_in
            grad = QRadialGradient(c, ro)
            grad.setColorAt(max(0.0, fr_in / max(fr_out, 1e-6)), color.lighter(115))
            grad.setColorAt(1.0, color.darker(120))
            p.setPen(Qt.NoPen)
            p.setBrush(grad)
            p.drawEllipse(c, ro, ro)
            if convective and ro - ri > 6:
                # convection cells: small loops in the shell
                n = max(5, int((ro - ri) / 9))
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(QColor(255, 255, 255, 38), 1))
                for k in range(n):
                    rr = ri + (k + 0.5) * (ro - ri) / n
                    cells = max(3, int(rr * math.radians(span) / 14))
                    for j in range(cells):
                        a = math.radians(start + (j + 0.5) * span / cells)
                        q = QPointF(c.x() + rr * math.cos(a), c.y() - rr * math.sin(a))
                        rad = (ro - ri) / n * 0.38
                        p.drawEllipse(q, rad, rad)

        # radiative body
        ring(1.0, 0.0, QColor(r, g, b).darker(115), False)
        env_col = QColor(230, 110, 70) if s.teff < 5500 else QColor(235, 150, 80)
        core_col = QColor(250, 240, 200)
        if conv_inner < 1.0:
            ring(1.0, conv_inner, env_col, True)
            rad_col = QColor(r, g, b).lighter(105)
            ring(conv_inner, 0.0, rad_col, False)
        if conv_core > 0:
            ring(conv_core, 0.0, QColor(255, 236, 190), True)
        if kw >= 2:
            if kw in (2, 3):
                core_col = QColor(250, 240, 200)   # inert helium
            elif kw == 4:
                core_col = QColor(255, 220, 160)   # helium burning
            elif kw in (5, 6):
                core_col = QColor(205, 225, 255)   # carbon-oxygen
            else:
                core_col = QColor(210, 235, 255)
            ring(core_frac, 0.0, core_col, kw == 4)
            if kw in (5, 6):
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(QColor(255, 200, 120, 170), 2))
                p.drawEllipse(c, rpx * core_frac * 1.25, rpx * core_frac * 1.25)
        elif kw in (0, 1) and conv_core == 0:
            ring(0.18, 0.0, QColor(255, 245, 215), False)
        p.restore()

        # wedge outline and a legend of the layers that are visible
        p.setPen(QPen(T.qc("#ffffff", 0.35), 1))
        p.setBrush(Qt.NoBrush)
        p.drawPath(wedge)
        legend = []
        if kw >= 2:
            name = {2: "helium core", 3: "helium core", 4: "helium-burning core", 5: "carbon–oxygen core",
                    6: "carbon–oxygen core"}.get(kw, "core")
            legend.append((core_col, name + ("  (enlarged)" if exaggerated else "")))
            if kw in (5, 6):
                legend.append((QColor(255, 200, 120), "helium-burning shell"))
        elif conv_core > 0:
            legend.append((QColor(255, 236, 190), "convective core"))
        elif kw == 1:
            legend.append((QColor(255, 245, 215), "hydrogen-burning core"))
        if kw != 0 and conv_inner > max(core_frac, conv_core) + 0.05:
            legend.append((QColor(r, g, b).lighter(105), "radiative zone"))
        if conv_inner < 1.0:
            legend.append((env_col, "fully convective" if kw == 0 else "convective envelope"))
        p.setFont(T.font(8, 500))
        y = 30
        for col_, text in legend:
            p.setPen(Qt.NoPen)
            p.setBrush(col_)
            p.drawRoundedRect(QRectF(12, y - 8, 10, 10), 2, 2)
            p.setPen(QColor(T.TEXT_2))
            p.drawText(QPointF(28, y + 1), text)
            y += 16

    def _draw_white_dwarf(self, p: QPainter, c: QPointF, rmax: float, s: cs.Sample) -> None:
        rpx = max(3.0, rmax * _r_to_frac(s.radius))
        r, g, b = blackbody(s.teff)
        if self.remnant_born is not None and s.kw in (11, 12):
            age = s.t - self.remnant_born
            if 0 <= age < 0.06:  # a planetary nebula is visible for some tens of kyr
                fr = 0.25 + 0.75 * age / 0.06
                alpha = int(160 * (1 - age / 0.06))
                neb = QRadialGradient(c, rmax * fr)
                neb.setColorAt(0.55, QColor(80, 220, 200, 0))
                neb.setColorAt(0.82, QColor(80, 220, 200, alpha))
                neb.setColorAt(0.93, QColor(240, 110, 120, alpha))
                neb.setColorAt(1.0, QColor(240, 110, 120, 0))
                p.setPen(Qt.NoPen)
                p.setBrush(neb)
                p.drawEllipse(c, rmax * fr, rmax * fr)
        halo = QRadialGradient(c, rpx * 4)
        halo.setColorAt(0, QColor(r, g, b, 160))
        halo.setColorAt(1, QColor(r, g, b, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(halo)
        p.drawEllipse(c, rpx * 4, rpx * 4)
        p.setBrush(QColor(r, g, b))
        p.drawEllipse(c, rpx, rpx)

    def _draw_neutron_star(self, p: QPainter, c: QPointF) -> None:
        p.save()
        p.translate(c)
        p.rotate(self.angle)
        for sign in (1, -1):
            beam = QPainterPath(QPointF(0, 0))
            beam.lineTo(QPointF(sign * 130, -18))
            beam.lineTo(QPointF(sign * 130, 18))
            beam.closeSubpath()
            g = QRadialGradient(QPointF(0, 0), 130)
            g.setColorAt(0, QColor(170, 230, 255, 170))
            g.setColorAt(1, QColor(170, 230, 255, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawPath(beam)
        p.restore()
        halo = QRadialGradient(c, 22)
        halo.setColorAt(0, QColor(220, 240, 255, 255))
        halo.setColorAt(1, QColor(120, 190, 255, 0))
        p.setBrush(halo)
        p.drawEllipse(c, 22, 22)
        p.setBrush(QColor(255, 255, 255))
        p.drawEllipse(c, 3.5, 3.5)

    def _draw_black_hole(self, p: QPainter, c: QPointF, s: cs.Sample) -> None:
        rs = 26.0
        disk = QConicalGradient(c, 30)
        for k, a in enumerate([0.0, 0.25, 0.5, 0.75, 1.0]):
            disk.setColorAt(a, QColor(255, 170, 80, 190 if k % 2 == 0 else 90))
        p.setPen(Qt.NoPen)
        p.setBrush(disk)
        p.drawEllipse(c, rs * 2.6, rs * 0.9)
        ring = QRadialGradient(c, rs * 1.6)
        ring.setColorAt(0.55, QColor(255, 190, 120, 0))
        ring.setColorAt(0.66, QColor(255, 210, 150, 230))
        ring.setColorAt(1.0, QColor(255, 140, 60, 0))
        p.setBrush(ring)
        p.drawEllipse(c, rs * 1.6, rs * 1.6)
        p.setBrush(QColor(0, 0, 0))
        p.drawEllipse(c, rs, rs)
        p.setFont(T.font(8, 600, mono=True))
        p.setPen(QColor(T.TEXT_2))
        r_s_km = 2.953 * s.mass
        p.drawText(QRectF(c.x() - 120, c.y() + rs * 1.8, 240, 16), Qt.AlignCenter,
                   f"Schwarzschild radius ≈ {r_s_km:.1f} km")
