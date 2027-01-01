"""Visual language of the desktop app.

The window is the sky: true black, no panels around the star. The only colour
in the interface is the light of the star on screen (``light()``), so a red
giant warms the controls and a blue star cools them. Type is one family in two
widths: Encode Sans Expanded for names, Semi Condensed for everything else.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QColor, QFont, QFontDatabase

from .util import blackbody

INK = "#000000"
RAISED = "#10141b"
LINE = "#232934"
TEXT = "#eef1f6"
TEXT_2 = "#a9b2c0"
TEXT_3 = "#7c8696"

# Pinned comparison tracks.
COMPARE = ["#5cc8ff", "#c79bff", "#5fe3a1", "#ff8fbf", "#f0dc6a", "#8fa8ff"]

DISPLAY = "Encode Sans Expanded"
BODY = "Encode Sans Semi Condensed"

_light = QColor(255, 226, 196)
_loaded = False


def load_fonts() -> None:
    global _loaded
    if _loaded:
        return
    for f in sorted((Path(__file__).parent / "fonts").glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(f))
    _loaded = True


def light() -> QColor:
    """The colour of the star on screen, lifted enough to read on black."""
    return QColor(_light)


def set_light(teff: float) -> bool:
    """Tint the interface for a surface temperature; True when the tint visibly changed."""
    global _light
    r, g, b = blackbody(max(2400.0, min(30000.0, teff or 6500.0)))
    top = max(r, g, b) / 255.0
    c = QColor(*(int(255 * ((v / 255.0 / top) ** 1.35) * 0.9 + 25) for v in (r, g, b)))
    if all(abs(x - y) < 3 for x, y in zip(c.getRgb()[:3], _light.getRgb()[:3])):
        return False
    _light = c
    return True


def qc(colour, alpha: float = 1.0) -> QColor:
    c = QColor(colour)
    c.setAlphaF(max(0.0, min(1.0, alpha)))
    return c


def font(size: float = 10.5, weight: int = 400, display: bool = False) -> QFont:
    f = QFont(DISPLAY if display else BODY)
    f.setPointSizeF(size)
    f.setWeight(QFont.Weight(600 if display else weight))
    f.setHintingPreference(QFont.PreferNoHinting)
    return f


def stylesheet() -> str:
    return f"""
    QMainWindow {{ background: {INK}; }}
    QLabel {{ color: {TEXT}; background: transparent; }}
    QLabel#second {{ color: {TEXT_2}; }}
    QLabel#third {{ color: {TEXT_3}; }}
    QToolTip {{ background: {RAISED}; color: {TEXT}; border: 1px solid {LINE}; padding: 6px 8px; }}
    QMenu {{ background: {RAISED}; color: {TEXT}; border: 1px solid {LINE}; padding: 6px 0; }}
    QMenu::item {{ padding: 7px 30px 7px 18px; }}
    QMenu::item:selected {{ background: {LINE}; }}
    QMenu::separator {{ height: 1px; background: {LINE}; margin: 6px 0; }}
    QDoubleSpinBox, QComboBox {{
        background: {RAISED}; color: {TEXT}; border: 1px solid {LINE}; border-radius: 4px; padding: 5px 8px;
        selection-background-color: #3a4456;
    }}
    QDoubleSpinBox:focus, QComboBox:focus {{ border-color: {TEXT_2}; }}
    QComboBox QAbstractItemView {{ background: {RAISED}; color: {TEXT}; border: 1px solid {LINE};
        selection-background-color: {LINE}; outline: none; }}
    QTableWidget {{ background: transparent; color: {TEXT}; border: none; outline: none;
        selection-background-color: {LINE}; selection-color: {TEXT}; }}
    QTableWidget::item {{ padding: 5px 4px; border-bottom: 1px solid {LINE}; }}
    QHeaderView, QHeaderView::section {{ background: transparent; color: {TEXT_3}; border: none; padding: 6px 4px; }}
    QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
    QScrollBar:vertical {{ background: transparent; width: 8px; }}
    QScrollBar::handle:vertical {{ background: {LINE}; border-radius: 4px; min-height: 30px; }}
    QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ height: 0; background: none; }}
    QMessageBox {{ background: {RAISED}; }}
    QMessageBox QPushButton {{ background: {LINE}; color: {TEXT}; border: none; border-radius: 4px; padding: 7px 18px; }}
    """
