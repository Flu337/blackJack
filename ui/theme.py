"""Dark theme palette and Qt stylesheet."""

from __future__ import annotations

from PySide6.QtGui import QColor, QPalette

# Palette -----------------------------------------------------------------
BG = "#101416"
BG_ALT = "#151a1d"
SURFACE = "#1b2124"
SURFACE_2 = "#232a2e"
SURFACE_3 = "#2c3439"
BORDER = "#333c41"
BORDER_LIGHT = "#465259"
TEXT = "#f1eee7"
TEXT_MUTED = "#a5ada9"
TEXT_DIM = "#737d7d"
ACCENT = "#c8a562"
ACCENT_HOVER = "#dabb7d"
GREEN = "#82ad91"
GREEN_DARK = "#335b43"
RED = "#c56e68"
RED_DARK = "#7f3a36"
GOLD = "#c8a562"
PURPLE = "#9c90b1"
CYAN = "#86aaa4"
FELT = "#143b33"
FELT_DARK = "#0f2d27"
FELT_LINE = "#3c6558"

ACTION_COLORS = {
    "HIT": GREEN,
    "STAND": ACCENT,
    "DOUBLE": "#c98f5a",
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
QLabel#badge[tone="good"] {{
    background: rgba(63,185,80,0.14);
    border: 1px solid rgba(63,185,80,0.45);
    color: {GREEN};
}}
QLabel#badge[tone="warn"] {{
    background: rgba(214,169,59,0.14);
    border: 1px solid rgba(214,169,59,0.45);
    color: {GOLD};
}}
QLabel#badge[tone="bad"] {{
    background: rgba(248,81,73,0.14);
    border: 1px solid rgba(248,81,73,0.45);
    color: {RED};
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

# The compact overlay and the table's recommendation rail use a few dedicated
# surfaces so they read as one finished desktop application rather than a stack
# of generic web cards.
STYLESHEET += f"""
QFrame#compactRoot {{
    background: {SURFACE};
    border: 1px solid {BORDER_LIGHT};
    border-radius: 10px;
}}
QFrame#compactFelt {{
    background: {FELT};
    border: 1px solid {FELT_LINE};
    border-radius: 6px;
}}
QFrame#compactRec {{
    background: {SURFACE_2};
    border: 1px solid {BORDER_LIGHT};
    border-radius: 6px;
}}
QLabel#compactTitle {{
    color: {TEXT};
    font-size: 14pt;
    font-weight: 700;
    letter-spacing: 1px;
}}
QLabel#compactSubtitle {{
    color: {ACCENT};
    font-size: 7pt;
    font-weight: 700;
    letter-spacing: 1.4px;
}}
QLabel#compactAction {{
    color: {TEXT};
    font-size: 24pt;
    font-weight: 800;
}}
QLabel#compactEv {{
    color: {TEXT};
    font-size: 12pt;
    font-weight: 700;
}}
QLabel#compactDetail {{
    color: {TEXT_MUTED};
    font-size: 8pt;
}}
QFrame#feltRule {{
    background: {FELT_LINE};
    border: none;
}}
QLabel#tableRole {{
    color: #d8c9a2;
    font-size: 8pt;
    font-weight: 700;
    letter-spacing: 1.6px;
}}
QLabel#tableRule {{
    color: #c7b78f;
    font-size: 9pt;
    letter-spacing: 1.2px;
}}
QFrame#recommendationPanel {{
    background: {SURFACE};
    border: 1px solid {BORDER_LIGHT};
    border-radius: 8px;
}}
QLabel#metricValue {{
    color: {TEXT};
    font-size: 15pt;
    font-weight: 700;
}}
QLabel#metricLabel {{
    color: {TEXT_MUTED};
    font-size: 7.5pt;
    font-weight: 700;
    letter-spacing: 1.1px;
}}
QPushButton[role="suit"] {{
    background: {SURFACE_2};
    border: 1px solid {BORDER};
    border-radius: 5px;
    padding: 2px;
}}
QPushButton[role="suit"]:hover {{
    background: {SURFACE_3};
    border-color: {BORDER_LIGHT};
}}
QPushButton[role="suit"]:checked {{
    background: #2a332f;
    border-color: {ACCENT};
}}
QPushButton[role="rank"] {{
    background: {SURFACE_2};
    border: 1px solid {BORDER};
    border-radius: 5px;
    color: {TEXT};
    font-size: 10pt;
    font-weight: 700;
    padding: 2px 4px;
}}
QPushButton[role="rank"]:hover {{
    background: {SURFACE_3};
    border-color: {ACCENT};
}}
QPushButton[role="icon"] {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 4px;
    padding: 0;
}}
QPushButton[role="icon"]:hover {{
    background: {SURFACE_3};
    border-color: {BORDER_LIGHT};
}}
QPushButton[role="icon"]:checked {{
    background: #2a332f;
    border-color: {ACCENT};
}}
QFrame#handPanel {{
    background: rgba(9, 23, 19, 0.55);
    border: 1px solid rgba(216, 201, 162, 0.22);
    border-radius: 8px;
}}
QFrame#handPanel[active="true"] {{
    background: rgba(200, 165, 98, 0.09);
    border: 2px solid {ACCENT};
}}
QPushButton[role="handSelect"] {{
    background: transparent;
    border: none;
    color: {TEXT};
    font-size: 9pt;
    font-weight: 700;
    text-align: left;
    padding: 1px 2px;
}}
QPushButton[role="handSelect"]:hover {{
    color: {ACCENT_HOVER};
}}
QLabel#handBadge {{
    color: {TEXT_MUTED};
    font-size: 7.5pt;
    font-weight: 700;
    letter-spacing: 1px;
    padding: 2px 6px;
    border: 1px solid transparent;
    border-radius: 6px;
}}
QLabel#handBadge[tone="good"] {{
    color: {GREEN};
    background: rgba(130, 173, 145, 0.10);
    border-color: rgba(130, 173, 145, 0.55);
}}
QLabel#handBadge[tone="warn"] {{
    color: {GOLD};
    background: rgba(200, 165, 98, 0.10);
    border-color: rgba(200, 165, 98, 0.50);
}}
QFrame#doublePanel {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 8px;
}}
QFrame#doublePanel[tone="good"] {{
    background: rgba(130, 173, 145, 0.08);
    border: 1px solid rgba(130, 173, 145, 0.65);
}}
QFrame#doublePanel[tone="warn"] {{
    background: rgba(200, 165, 98, 0.07);
    border: 1px solid rgba(200, 165, 98, 0.55);
}}
QFrame#doublePanel[tone="bad"] {{
    background: rgba(197, 110, 104, 0.08);
    border: 1px solid rgba(197, 110, 104, 0.55);
}}
QLabel#doubleIndicator {{
    color: {TEXT};
    font-size: 9pt;
    font-weight: 800;
    letter-spacing: 0.7px;
}}
QLabel#doubleStrength {{
    color: {GREEN};
    font-size: 8pt;
    font-weight: 700;
    letter-spacing: 0.7px;
}}
"""


def action_color(action: str) -> str:
    return ACTION_COLORS.get(action, ACCENT)


def apply_theme(app) -> None:
    app.setStyle("Fusion")
    apply_palette(app)
    app.setStyleSheet(STYLESHEET)
