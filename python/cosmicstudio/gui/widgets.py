"""Hand-drawn controls lit by the star."""
from __future__ import annotations

import math
from typing import List, Sequence

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QAbstractButton, QLabel, QSizePolicy, QWidget

from . import theme as T
from .util import blackbody


def label(text: str = "", size: float = 10.5, weight: int = 400, name: str = "", display: bool = False,
          wrap: bool = False) -> QLabel:
    lab = QLabel(text)
    lab.setFont(T.font(size, weight, display))
    if name:
        lab.setObjectName(name)
    lab.setWordWrap(wrap)
    return lab


def _focus_ring(p: QPainter, w: QWidget, r: float = 4) -> None:
    if w.hasFocus():
        p.setPen(QPen(T.light(), 1.4))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(w.rect()).adjusted(1, 1, -1, -1), r, r)


class TextButton(QAbstractButton):
    """Plain words that act; `solid` fills it with starlight."""

    def __init__(self, text: str, solid: bool = False, size: float = 10.5, checkable: bool = False):
        super().__init__()
        self.setText(text)
        self.setAccessibleName(text)
        self.solid = solid
        self.setFont(T.font(size, 600 if solid else 500))
        self.setCheckable(checkable)
        self.setFocusPolicy(Qt.TabFocus)
        self.setCursor(Qt.PointingHandCursor)

    def sizeHint(self):
        return QSize(self.fontMetrics().horizontalAdvance(self.text()) + (32 if self.solid else 20), 34)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        hover = self.underMouse()
        p.setPen(Qt.NoPen)
        if self.solid or self.isChecked():
            c = T.light()
            p.setBrush(c.lighter(112) if hover else c)
            p.drawRoundedRect(r, 4, 4)
            p.setPen(QColor("#000000"))
        else:
            if hover or self.isDown():
                p.setBrush(QColor(T.LINE))
                p.drawRoundedRect(r, 4, 4)
            p.setPen(QColor(T.TEXT if hover else T.TEXT_2))
        p.setFont(self.font())
        p.drawText(r, Qt.AlignCenter, self.text())
        _focus_ring(p, self)


class IconButton(QAbstractButton):
    def __init__(self, kind: str, tip: str, size: int = 36):
        super().__init__()
        self.kind = kind
        self.setToolTip(tip)
        self.setAccessibleName(tip)
        self.setFixedSize(size, size)
        self.setFocusPolicy(Qt.TabFocus)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        s = self.width() / 36.0
        c = QPointF(self.width() / 2, self.height() / 2)
        big = self.kind in ("play", "pause")
        if big:
            g = T.light()
            p.setPen(Qt.NoPen)
            p.setBrush(g.lighter(112) if self.underMouse() else g)
            p.drawEllipse(c, self.width() / 2 - 2, self.height() / 2 - 2)
            ink = QColor("#000000")
            s *= 0.8
        else:
            ink = QColor(T.TEXT if self.underMouse() else T.TEXT_2)
        p.setBrush(ink)
        p.setPen(Qt.NoPen)

        def poly(*pts):
            path = QPainterPath(QPointF(c.x() + pts[0][0] * s, c.y() + pts[0][1] * s))
            for x, y in pts[1:]:
                path.lineTo(c.x() + x * s, c.y() + y * s)
            path.closeSubpath()
            p.drawPath(path)

        def bar(x, w, h):
            p.drawRect(QRectF(c.x() + x * s, c.y() - h * s / 2, w * s, h * s))

        if self.kind == "play":
            poly((-5, -8), (9, 0), (-5, 8))
        elif self.kind == "pause":
            bar(-6.5, 4.5, 15)
            bar(2, 4.5, 15)
        elif self.kind == "prev":
            bar(-7, 2, 12)
            poly((6, -6), (-4, 0), (6, 6))
        elif self.kind == "next":
            bar(5, 2, 12)
            poly((-6, -6), (4, 0), (-6, 6))
        elif self.kind == "restart":
            p.setPen(QPen(ink, 1.9 * s))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(c.x() - 6.5 * s, c.y() - 6.5 * s, 13 * s, 13 * s), 130 * 16, 290 * 16)
            p.setPen(Qt.NoPen)
            p.setBrush(ink)
            poly((-9, -7.5), (-1.5, -7.5), (-5.5, -1))
        _focus_ring(p, self, self.width() / 2)


class Segmented(QWidget):
    changed = Signal(int)

    def __init__(self, options: Sequence[str], index: int = 0, size: float = 10.5):
        super().__init__()
        self.options: List[str] = list(options)
        self.index = index
        self.setFont(T.font(size, 500))
        self.setFocusPolicy(Qt.TabFocus)
        self.setCursor(Qt.PointingHandCursor)
        fm = self.fontMetrics()
        self._w = [fm.horizontalAdvance(o) + 26 for o in self.options]
        self.setFixedSize(sum(self._w) + 4, 34)
        self.setAccessibleName(", ".join(self.options))

    def set_index(self, i: int, emit: bool = False) -> None:
        if i != self.index:
            self.index = i
            self.update()
            if emit:
                self.changed.emit(i)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(QPen(QColor(T.LINE), 1))
        p.setBrush(T.qc("#000000", 0.5))
        p.drawRoundedRect(r, 5, 5)
        x = 2.0
        p.setFont(self.font())
        for i, o in enumerate(self.options):
            b = QRectF(x, 2, self._w[i], self.height() - 4)
            if i == self.index:
                p.setPen(Qt.NoPen)
                p.setBrush(T.light())
                p.drawRoundedRect(b.adjusted(1, 1, -1, -1), 3.5, 3.5)
                p.setPen(QColor("#000000"))
            else:
                p.setPen(QColor(T.TEXT_2))
            p.drawText(b, Qt.AlignCenter, o)
            x += self._w[i]
        _focus_ring(p, self)

    def mousePressEvent(self, e):
        x = e.position().x() - 2
        for i, w in enumerate(self._w):
            if x < w:
                self.set_index(i, True)
                return
            x -= w

    def keyPressEvent(self, e):
        d = {Qt.Key_Left: -1, Qt.Key_Right: 1}.get(e.key())
        if d:
            self.set_index(max(0, min(len(self.options) - 1, self.index + d)), True)
        else:
            super().keyPressEvent(e)


class LightSlider(QWidget):
    """Slider over 0 … 1 with optional tick labels."""

    moved = Signal(float)

    def __init__(self, value: float = 0.0, ticks=(), name: str = ""):
        super().__init__()
        self.value = value
        self.ticks = list(ticks)  # (position, text)
        self.setFixedHeight(40 if self.ticks else 24)
        self.setMinimumWidth(120)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFocusPolicy(Qt.TabFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(name)

    def set_value(self, v: float) -> None:
        self.value = max(0.0, min(1.0, v))
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, y = self.width() - 18, 12.0
        x = 9 + w * self.value
        p.setPen(QPen(QColor(T.LINE), 3, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(9, y), QPointF(9 + w, y))
        p.setPen(QPen(T.light(), 3, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(9, y), QPointF(x, y))
        p.setFont(T.font(9))
        for pos, text in self.ticks:
            tw = p.fontMetrics().horizontalAdvance(text)
            tx = min(max(0.0, 9 + w * pos - tw / 2), self.width() - tw)
            p.setPen(QColor(T.TEXT_3))
            p.drawText(QPointF(tx, 36), text)
        p.setPen(QPen(QColor("#000000"), 2))
        p.setBrush(T.light())
        p.drawEllipse(QPointF(x, y), 8.5, 8.5)
        if self.hasFocus():
            p.setPen(QPen(QColor(T.TEXT), 1.4))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(x, y), 10.5, 10.5)

    def _to(self, x: float) -> None:
        self.set_value((x - 9) / max(1, self.width() - 18))
        self.moved.emit(self.value)

    def mousePressEvent(self, e):
        self._to(e.position().x())

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.LeftButton:
            self._to(e.position().x())

    def keyPressEvent(self, e):
        d = {Qt.Key_Left: -0.01, Qt.Key_Right: 0.01, Qt.Key_Down: -0.01, Qt.Key_Up: 0.01}.get(e.key())
        if d:
            self.set_value(self.value + d)
            self.moved.emit(self.value)
        else:
            super().keyPressEvent(e)


class StarItem(QAbstractButton):
    """A star by name, drawn in its own colour and (log) size."""

    def __init__(self, name: str, teff: float, radius: float, tip: str = ""):
        super().__init__()
        self.setText(name)
        self.setAccessibleName(name)
        self.setToolTip(tip)
        self.rgb = blackbody(teff)
        self.r = 2.6 + 3.1 * max(0.0, math.log10(max(radius, 0.1)) + 1)
        self.setCheckable(True)
        self.setFixedHeight(31)
        self.setFont(T.font(11, 400))
        self.setFocusPolicy(Qt.TabFocus)
        self.setCursor(Qt.PointingHandCursor)

    def sizeHint(self):
        return QSize(180, 31)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QPointF(16, self.height() / 2)
        on = self.isChecked()
        col = QColor(*self.rgb)
        if on or self.underMouse():
            halo = min(15.0, self.r * 2.6)
            g = QRadialGradient(c, halo)
            g.setColorAt(min(0.8, self.r / halo), T.qc(col, 0.55))
            g.setColorAt(1.0, T.qc(col, 0.0))
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawEllipse(c, halo, halo)
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        p.drawEllipse(c, self.r, self.r)
        f = T.font(11, 600 if on else 400)
        p.setFont(f)
        p.setPen(QColor(T.TEXT if on or self.underMouse() else T.TEXT_2))
        p.drawText(QRectF(36, 0, self.width() - 36, self.height()), Qt.AlignVCenter | Qt.AlignLeft, self.text())
        _focus_ring(p, self)


class Swatch(QWidget):
    def __init__(self, colour: str):
        super().__init__()
        self.colour = colour
        self.setFixedSize(18, 18)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.colour))
        p.drawRoundedRect(QRectF(2, 7, 14, 4), 2, 2)
