"""Dark theme palette and Qt stylesheet."""

from __future__ import annotations

from PySide6.QtGui import QColor, QPalette

# Palette -----------------------------------------------------------------
BG = "#0b0f14"
BG_ALT = "#0f141b"
SURFACE = "#151b24"
SURFACE_2 = "#1a2230"
SURFACE_3 = "#202a39"
BORDER = "#26313f"
BORDER_LIGHT = "#334052"
TEXT = "#e7edf4"
TEXT_MUTED = "#8d9aa8"
TEXT_DIM = "#5f6c7a"
ACCENT = "#2f81f7"
ACCENT_HOVER = "#4b93ff"
GREEN = "#3fb950"
GREEN_DARK = "#1f6f36"
RED = "#f85149"
RED_DARK = "#8e2f2b"
GOLD = "#d6a93b"
PURPLE = "#a371f7"
CYAN = "#39c5cf"

ACTION_COLORS = {
    "HIT": GREEN,
    "STAND": ACCENT,
    "DOUBLE": GOLD,
    "SPLIT": PURPLE,
    "SURRENDER": RED,
}

OUTCOME_COLORS = {
    "win": GREEN,
    "loss": RED,
    "push": GOLD,
    "surrender": TEXT_MUTED,
    "blackjack": GOLD,
}

FONT_FAMILY = "Segoe UI"


def apply_palette(app) -> None:
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(BG))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Base, QColor("#0f151e"))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(SURFACE))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(SURFACE_2))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Text, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Button, QColor(SURFACE_2))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.BrightText, QColor(RED))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(ACCENT))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(TEXT_DIM))
    app.setPalette(palette)


STYLESHEET = f"""
* {{
    font-family: "{FONT_FAMILY}";
    outline: none;
}}
QMainWindow, QDialog {{
    background: {BG};
}}
QWidget {{
    color: {TEXT};
    font-size: 10pt;
}}
QToolTip {{
    background: {SURFACE_2};
    color: {TEXT};
    border: 1px solid {BORDER_LIGHT};
    border-radius: 6px;
    padding: 6px;
}}
QFrame#sidebar {{
    background: {BG_ALT};
    border-right: 1px solid {BORDER};
}}
QFrame#panel, QFrame#statTile, QFrame#recommendationPanel {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}
QFrame#statTile {{
    background: {SURFACE};
}}
QFrame#recommendationPanel {{
    border: 1px solid {BORDER_LIGHT};
}}
QFrame#divider {{
    background: {BORDER};
    max-height: 1px;
    min-height: 1px;
    border: none;
}}
QLabel#appTitle {{
    font-size: 14pt;
    font-weight: 800;
    color: {TEXT};
}}
QLabel#appSubtitle {{
    font-size: 8pt;
    color: {TEXT_MUTED};
    letter-spacing: 1px;
}}
QLabel#pageTitle {{
    font-size: 20pt;
    font-weight: 800;
}}
QLabel#pageSubtitle {{
    font-size: 9.5pt;
    color: {TEXT_MUTED};
}}
QLabel#sectionTitle {{
    font-size: 8.5pt;
    font-weight: 700;
    color: {TEXT_MUTED};
    letter-spacing: 1.5px;
}}
QLabel#cardTotal {{
    font-size: 15pt;
    font-weight: 800;
}}
QLabel#hint {{
    color: {TEXT_MUTED};
    font-size: 9pt;
}}
QLabel#smallHint {{
    color: {TEXT_DIM};
    font-size: 8.5pt;
}}
QLabel#hugeAction {{
    font-size: 30pt;
    font-weight: 900;
}}
QLabel#evBig {{
    font-size: 15pt;
    font-weight: 800;
}}
QLabel#statTitle {{
    font-size: 8.5pt;
    font-weight: 700;
    color: {TEXT_MUTED};
    letter-spacing: 1px;
}}
QLabel#statValue {{
    font-size: 19pt;
    font-weight: 800;
}}
QLabel#statHint {{
    font-size: 8.5pt;
    color: {TEXT_MUTED};
}}
QLabel#badge {{
    background: {SURFACE_3};
    border: 1px solid {BORDER_LIGHT};
    border-radius: 9px;
    padding: 3px 9px;
    font-size: 8.5pt;
    font-weight: 700;
    color: {TEXT_MUTED};
}}
QLabel#badgeGood {{
    background: rgba(63,185,80,0.14);
    border: 1px solid rgba(63,185,80,0.45);
    color: {GREEN};
    border-radius: 9px;
    padding: 3px 9px;
    font-size: 8.5pt;
    font-weight: 700;
}}
QLabel#badgeWarn {{
    background: rgba(214,169,59,0.14);
    border: 1px solid rgba(214,169,59,0.45);
    color: {GOLD};
    border-radius: 9px;
    padding: 3px 9px;
    font-size: 8.5pt;
    font-weight: 700;
}}
QLabel#badgeBad {{
    background: rgba(248,81,73,0.14);
    border: 1px solid rgba(248,81,73,0.45);
    color: {RED};
    border-radius: 9px;
    padding: 3px 9px;
    font-size: 8.5pt;
    font-weight: 700;
}}
QLabel#explanation {{
    color: #c3ceda;
    font-size: 9.5pt;
    line-height: 1.35;
}}
QPushButton {{
    background: {SURFACE_2};
    border: 1px solid {BORDER_LIGHT};
    border-radius: 8px;
    padding: 7px 12px;
    color: {TEXT};
    font-weight: 600;
}}
QPushButton:hover {{
    background: {SURFACE_3};
    border-color: #42536a;
}}
QPushButton:pressed {{
    background: #121922;
}}
QPushButton:disabled {{
    color: {TEXT_DIM};
    background: #131922;
    border-color: #222c38;
}}
QPushButton[role="primary"] {{
    background: {ACCENT};
    border-color: {ACCENT};
    color: #ffffff;
}}
QPushButton[role="primary"]:hover {{
    background: {ACCENT_HOVER};
    border-color: {ACCENT_HOVER};
}}
QPushButton[role="danger"] {{
    background: rgba(248,81,73,0.14);
    border-color: rgba(248,81,73,0.55);
    color: {RED};
}}
QPushButton[role="danger"]:hover {{
    background: rgba(248,81,73,0.24);
}}
QPushButton[role="ghost"] {{
    background: transparent;
    border-color: transparent;
    color: {TEXT_MUTED};
}}
QPushButton[role="ghost"]:hover {{
    background: {SURFACE_2};
    color: {TEXT};
}}
QPushButton[role="nav"] {{
    background: transparent;
    border: none;
    border-left: 3px solid transparent;
    border-radius: 7px;
    text-align: left;
    padding: 10px 14px;
    color: {TEXT_MUTED};
    font-weight: 600;
}}
QPushButton[role="nav"]:hover {{
    background: {SURFACE};
    color: {TEXT};
}}
QPushButton[role="nav"]:checked {{
    background: {SURFACE_2};
    border-left: 3px solid {ACCENT};
    color: {TEXT};
}}
QPushButton[role="rank"] {{
    font-size: 12.5pt;
    font-weight: 800;
    min-height: 34px;
    padding: 7px 4px;
    background: {SURFACE_2};
}}
QPushButton[role="rank"]:hover {{
    background: {SURFACE_3};
    border-color: {ACCENT};
}}
QPushButton[role="rank"][ace="true"] {{
    color: {GOLD};
}}
QPushButton[role="action"] {{
    min-height: 32px;
    padding: 7px 6px;
    font-size: 9pt;
}}
QPushButton[role="action"]:checked {{
    background: rgba(47,129,247,0.22);
    border: 1px solid {ACCENT};
    color: #ffffff;
}}
QPushButton[role="target"] {{
    padding: 8px 18px;
}}
QPushButton[role="target"]:checked {{
    background: rgba(47,129,247,0.20);
    border: 1px solid {ACCENT};
    color: #ffffff;
}}
QPushButton[role="samples"] {{
    padding: 8px 4px;
}}
QPushButton[role="samples"]:checked {{
    background: rgba(47,129,247,0.20);
    border: 1px solid {ACCENT};
}}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: #0e151e;
    border: 1px solid {BORDER_LIGHT};
    border-radius: 6px;
    padding: 6px 8px;
    min-height: 18px;
    selection-background-color: {ACCENT};
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
    border-color: {ACCENT};
}}
QSpinBox::up-button, QDoubleSpinBox::up-button,
QSpinBox::down-button, QDoubleSpinBox::down-button {{
    width: 16px;
    background: {SURFACE_2};
    border: none;
}}
QComboBox::drop-down {{
    border: none;
    width: 20px;
}}
QComboBox QAbstractItemView {{
    background: {SURFACE};
    border: 1px solid {BORDER_LIGHT};
    selection-background-color: {ACCENT};
    padding: 4px;
}}
QCheckBox {{
    spacing: 8px;
    color: {TEXT};
}}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid {BORDER_LIGHT};
    background: #0e151e;
}}
QCheckBox::indicator:hover {{
    border-color: {ACCENT};
}}
QCheckBox::indicator:checked {{
    background: {ACCENT};
    border-color: {ACCENT};
    image: none;
}}
QProgressBar {{
    background: #0d141d;
    border: none;
    border-radius: 4px;
    min-height: 8px;
    max-height: 8px;
    text-align: center;
    color: transparent;
}}
QProgressBar::chunk {{
    border-radius: 4px;
    background: {ACCENT};
}}
QTableWidget {{
    background: #0e141d;
    alternate-background-color: #111923;
    border: 1px solid {BORDER};
    border-radius: 10px;
    gridline-color: #1d2733;
    selection-background-color: #1c3350;
    selection-color: {TEXT};
}}
QTableWidget::item {{
    padding: 6px;
}}
QHeaderView::section {{
    background: {SURFACE};
    color: {TEXT_MUTED};
    border: none;
    border-bottom: 1px solid {BORDER};
    padding: 8px;
    font-size: 8.5pt;
    font-weight: 700;
}}
QTableCornerButton::section {{
    background: {SURFACE};
    border: none;
}}
QScrollArea {{
    background: transparent;
    border: none;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: #3b4a5e;
    border-radius: 4px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{
    background: #4b5d74;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: #3b4a5e;
    border-radius: 4px;
    min-width: 30px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}
QSlider::groove:horizontal {{
    height: 4px;
    background: #222d3a;
    border-radius: 2px;
}}
QSlider::sub-page:horizontal {{
    background: {ACCENT};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    background: {TEXT};
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
}}
QMenu {{
    background: {SURFACE};
    border: 1px solid {BORDER_LIGHT};
    border-radius: 8px;
    padding: 6px;
}}
QMenu::item {{
    padding: 7px 26px 7px 14px;
    border-radius: 5px;
}}
QMenu::item:selected {{
    background: {SURFACE_3};
}}
QStatusBar {{
    background: {BG_ALT};
    color: {TEXT_MUTED};
    border-top: 1px solid {BORDER};
    font-size: 8.5pt;
}}
QStatusBar::item {{
    border: none;
}}
QSplitter::handle {{
    background: transparent;
}}
QSizeGrip {{
    background: transparent;
}}
"""


def action_color(action: str) -> str:
    return ACTION_COLORS.get(action, ACCENT)


def apply_theme(app) -> None:
    app.setStyle("Fusion")
    apply_palette(app)
    app.setStyleSheet(STYLESHEET)
