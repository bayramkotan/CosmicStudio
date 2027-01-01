"""Visual language of the desktop app.

A dark "observatory" palette: near-black ink with a faint blue cast, warm
starlight amber for interaction and focus, and the engine's phase colours for
data. Numbers are set in a tabular monospace so that they don't jitter while
the simulation plays.
"""
from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QFontDatabase

INK = "#090c12"
PANEL = "#0f131b"
PANEL_2 = "#141a24"
LINE = "#1e2633"
LINE_2 = "#2a3444"
TEXT = "#e6e9ef"
TEXT_2 = "#a3acbb"
TEXT_3 = "#6b7587"
ACCENT = "#ffb454"
ACCENT_2 = "#ffd08a"
ICE = "#7ee0ff"
DANGER = "#ff6b6b"

# Categorical colours for pinned comparison tracks (validated against INK for contrast).
COMPARE = ["#7ee0ff", "#c9a2ff", "#7ef0b0", "#ff9ec7", "#f2e27e", "#9fb4ff"]


def qc(hex_: str, alpha: float = 1.0) -> QColor:
    c = QColor(hex_)
    c.setAlphaF(max(0.0, min(1.0, alpha)))
    return c


def _pick(candidates, fallback):
    fams = set(QFontDatabase.families())
    for c in candidates:
        if c in fams:
            return c
    return fallback


_SANS = None
_MONO = None


def sans_family() -> str:
    global _SANS
    if _SANS is None:
        _SANS = _pick(["Inter", "Inter Variable", "Segoe UI Variable Text", "Segoe UI", "SF Pro Text", "Cantarell",
                       "Noto Sans", "DejaVu Sans"], QFont().family())
    return _SANS


def mono_family() -> str:
    global _MONO
    if _MONO is None:
        _MONO = _pick(["JetBrains Mono", "Cascadia Mono", "SF Mono", "Consolas", "Fira Code", "Noto Sans Mono",
                       "DejaVu Sans Mono"], "monospace")
    return _MONO


def font(size: float = 10, weight: int = 400, mono: bool = False, spacing: float = 0.0) -> QFont:
    f = QFont(mono_family() if mono else sans_family())
    f.setPointSizeF(size)
    f.setWeight(QFont.Weight(weight))
    if spacing:
        f.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
    if mono:
        f.setStyleHint(QFont.Monospace)
    return f


def stylesheet() -> str:
    return f"""
    QMainWindow, QWidget#root {{ background: {INK}; }}
    QWidget {{ color: {TEXT}; }}
    QToolTip {{ background: {PANEL_2}; color: {TEXT}; border: 1px solid {LINE_2}; padding: 6px 8px; border-radius: 6px; }}
    QFrame#panel {{ background: {PANEL}; border: 1px solid {LINE}; border-radius: 12px; }}
    QLabel#eyebrow {{ color: {TEXT_3}; font-size: 8pt; font-weight: 600; letter-spacing: 1.4px; }}
    QLabel#muted {{ color: {TEXT_2}; }}
    QLabel#dim {{ color: {TEXT_3}; }}
    QPushButton {{
        background: {PANEL_2}; color: {TEXT}; border: 1px solid {LINE_2}; border-radius: 8px;
        padding: 6px 12px; font-weight: 500;
    }}
    QPushButton:hover {{ border-color: {TEXT_3}; background: #18202c; }}
    QPushButton:pressed {{ background: {LINE}; }}
    QPushButton:checked {{ background: {qc(ACCENT, 0.14).name(QColor.HexArgb)}; border-color: {ACCENT}; color: {ACCENT_2}; }}
    QPushButton#primary {{ background: {ACCENT}; color: #1b1207; border: none; font-weight: 650; }}
    QPushButton#primary:hover {{ background: {ACCENT_2}; }}
    QPushButton#chip {{ padding: 4px 8px; border-radius: 13px; color: {TEXT_2}; }}
    QPushButton#chip:hover {{ color: {TEXT}; }}
    QPushButton#chip:checked {{ color: {ACCENT_2}; }}
    QPushButton#ghost {{ background: transparent; border: none; color: {TEXT_2}; padding: 4px 6px; }}
    QPushButton#ghost:hover {{ color: {TEXT}; }}
    QSlider::groove:horizontal {{ height: 4px; background: {LINE_2}; border-radius: 2px; }}
    QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 2px; }}
    QSlider::handle:horizontal {{
        width: 16px; height: 16px; margin: -6px 0; border-radius: 8px;
        background: {TEXT}; border: 3px solid {INK};
    }}
    QSlider::handle:horizontal:hover {{ background: {ACCENT_2}; }}
    QTabWidget::pane {{ border: none; }}
    QTabBar::tab {{
        background: transparent; color: {TEXT_3}; padding: 8px 14px; margin-right: 2px;
        border: none; border-bottom: 2px solid transparent; font-weight: 600;
    }}
    QTabBar::tab:selected {{ color: {TEXT}; border-bottom-color: {ACCENT}; }}
    QTabBar::tab:hover {{ color: {TEXT_2}; }}
    QTableWidget {{
        background: transparent; border: none; gridline-color: {LINE}; color: {TEXT};
        selection-background-color: {qc(ACCENT, 0.18).name(QColor.HexArgb)}; selection-color: {TEXT};
    }}
    QHeaderView::section {{
        background: transparent; color: {TEXT_3}; border: none; border-bottom: 1px solid {LINE};
        padding: 6px 8px; font-size: 8pt; font-weight: 600;
    }}
    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: {LINE_2}; border-radius: 4px; min-height: 30px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
    QMenuBar {{ background: {INK}; color: {TEXT_2}; }}
    QMenuBar::item:selected {{ background: {PANEL_2}; color: {TEXT}; }}
    QMenu {{ background: {PANEL_2}; border: 1px solid {LINE_2}; padding: 4px; border-radius: 8px; }}
    QMenu::item {{ padding: 6px 18px; border-radius: 5px; }}
    QMenu::item:selected {{ background: {LINE_2}; }}
    QStatusBar {{ background: {INK}; color: {TEXT_3}; }}
    QComboBox {{ background: {PANEL_2}; border: 1px solid {LINE_2}; border-radius: 8px; padding: 5px 10px; }}
    QComboBox QAbstractItemView {{ background: {PANEL_2}; border: 1px solid {LINE_2}; selection-background-color: {LINE_2}; }}
    QScrollArea {{ background: transparent; border: none; }}
    """
