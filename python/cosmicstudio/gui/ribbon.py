"""The star's whole life as a ribbon: its real colour, as thick as the star is wide."""
from __future__ import annotations

import bisect
import math
from typing import List, Optional

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QToolTip, QWidget

import cosmicstudio as cs

from . import i18n
from . import theme as T

from .util import blackbody


class Ribbon(QWidget):
    scrubbed = Signal(float)

    PAD = 12

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(92)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.track: Optional[cs.Track] = None
        self.pos = 0.0
        self.true_time = False
        self.plain = True
        self._story: List[float] = []  # narrative position 0 … 1 of every sample
        self._shown: List[float] = []
        self._pix: Optional[QPixmap] = None

    def set_track(self, t: cs.Track) -> None:
        self.track = t
        n = len(t.samples)
        w = [max(0.6, math.sqrt(p.end_index - p.start_index + 1) / 10) for p in t.phases]
        w[-1] = min(w[-1], 0.8) if t.phases[-1].kw >= 10 else w[-1]
        tot, x, out = sum(w), 0.0, [0.0] * n
        for p, k in zip(t.phases, w):
            last = p is t.phases[-1]
            m = max(1, (p.end_index - p.start_index))
            for i in range(p.start_index, n if last else p.end_index):
                out[i] = x + k / tot * (i - p.start_index) / m
            x += k / tot
        self._story = out
        self._remap()

    def set_true_time(self, on: bool) -> None:
        self.true_time = on
        self._remap()

    def _remap(self) -> None:
        if self.track is None:
            return
        if self.true_time:
            end = self.track.death_time or self.track.final.t
            tail = max(1e-9, self.track.final.t - end)
            self._shown = [0.94 * s.t / end if s.t <= end else 0.94 + 0.06 * (s.t - end) / tail for s in self.track.samples]
        else:
            self._shown = self._story
        self._pix = None
        self.update()

    def set_position(self, idx: float) -> None:
        self.pos = idx
        self.update()

    @staticmethod
    def _at(table: List[float], idx: float) -> float:
        i = int(max(0, min(len(table) - 1, math.floor(idx))))
        j = min(len(table) - 1, i + 1)
        return table[i] + (idx - i) * (table[j] - table[i])

    @staticmethod
    def _find(table: List[float], x: float) -> float:
        i = max(0, min(len(table) - 2, bisect.bisect_right(table, x) - 1))
        d = table[i + 1] - table[i]
        return float(i) if d <= 0 else i + max(0.0, min(1.0, (x - table[i]) / d))

    def story_of(self, idx: float) -> float:
        return self._at(self._story, idx)

    def index_at_story(self, x: float) -> float:
        if x >= self._story[-1]:
            return float(len(self._story) - 1)
        return self._find(self._story, x)

    # ------------------------------------------------------------------ painting
    def _x(self, idx: float) -> float:
        return self.PAD + (self.width() - 2 * self.PAD) * self._at(self._shown, idx)

    def _paint_ribbon(self) -> QPixmap:
        dpr = self.devicePixelRatioF()
        w = int(self.width() * dpr)
        pm = QPixmap(w, int(self.height() * dpr))
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        mid = 48.0 * dpr
        span = w - 2 * self.PAD * dpr
        top = self._shown[-1]
        for x in range(int(self.PAD * dpr), int(w - self.PAD * dpr)):
            u = (x - self.PAD * dpr) / span
            if u > top + 1e-9:
                break
            s = self.track.samples[int(round(self._find(self._shown, u)))]
            if s.kw >= 14:
                half, c = 1.0, QColor(90, 98, 115)
            elif s.kw >= 10:
                half, c = 1.4, QColor(*blackbody(min(s.teff, 20000)))
            else:
                half = 2.5 + 14.5 * max(0.0, min(1.0, (math.log10(max(s.radius, 0.1)) + 1) / 4.2))
                c = QColor(*blackbody(s.teff))
            half *= dpr
            p.fillRect(QRectF(x, mid - half, 1, 2 * half), c)
        p.end()
        pm.setDevicePixelRatio(dpr)
        return pm

    def resizeEvent(self, _e):
        self._pix = None

    def paintEvent(self, _e):
        if self.track is None:
            return
        if self._pix is None:
            self._pix = self._paint_ribbon()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        x = self._x(self.pos)
        p.setOpacity(0.34)
        p.drawPixmap(0, 0, self._pix)
        p.setOpacity(1.0)
        p.save()
        p.setClipRect(QRectF(0, 0, x, self.height()))
        p.drawPixmap(0, 0, self._pix)
        p.restore()
        # phase names under the ribbon, skipping those without room
        right = -1e9
        for ph in self.track.phases:
            x0 = self._x(ph.start_index)
            x1 = self._x(ph.end_index)
            here = ph.start_index <= self.pos and (self.pos < ph.end_index or ph is self.track.phases[-1])
            if ph.start_index:
                p.setPen(QPen(QColor(0, 0, 0), 2))
                p.drawLine(QPointF(x0, 26), QPointF(x0, 70))
            name = i18n.story(ph.kw)[0] if self.plain else i18n.phase_name(cs.phase_info(ph.kw))
            f = T.font(9.5, 600 if here else 400)
            p.setFont(f)
            room = max(x1 - x0, 0) + (40 if here else 0)
            text = p.fontMetrics().elidedText(name, Qt.ElideRight, int(max(room, 0)))
            tw = p.fontMetrics().horizontalAdvance(text)
            if len(text) < 4 or x0 < right or x0 + tw > self.width() + 4:
                if here:
                    tw = p.fontMetrics().horizontalAdvance(name)
                    x0, text = min(x0, self.width() - tw - 4), name
                    if x0 < right:
                        continue
                else:
                    continue
            p.setPen(QColor(T.TEXT if here else T.TEXT_3))
            p.drawText(QPointF(x0 + 1, 86), text)
            right = x0 + tw + 10
        c = T.light()
        p.setPen(QPen(QColor("#ffffff"), 2))
        p.drawLine(QPointF(x, 20), QPointF(x, 72))
        p.setPen(QPen(QColor("#000000"), 2))
        p.setBrush(c)
        p.drawEllipse(QPointF(x, 18), 7, 7)

    # ------------------------------------------------------------------ interaction
    def _idx(self, px: float) -> float:
        u = (px - self.PAD) / max(1, self.width() - 2 * self.PAD)
        if u >= self._shown[-1]:
            return float(len(self._shown) - 1)
        return self._find(self._shown, max(0.0, u))

    def mousePressEvent(self, e):
        if self.track:
            self.scrubbed.emit(self._idx(e.position().x()))

    def mouseMoveEvent(self, e):
        if not self.track:
            return
        i = self._idx(e.position().x())
        if e.buttons() & Qt.LeftButton:
            self.scrubbed.emit(i)
        else:
            s = self.track.samples[int(i)]
            QToolTip.showText(e.globalPosition().toPoint(), f"{i18n.phase_name(s.phase)}\n{i18n.age(s.t)}", self)
