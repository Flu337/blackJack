"""Frameless always-on-top compact overlay."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizeGrip,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from config.settings import AppSettings
from engine.hand import hand_value

from . import theme
from .state import GameState
from .widgets import CardRow


class CompactWindow(QWidget):
    open_main = Signal()
    hidden = Signal()
    opacity_changed = Signal(float)
    topmost_changed = Signal(bool)

    def __init__(self, settings: AppSettings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.settings = settings
        self._drag_offset: QPoint | None = None
        self.setWindowTitle("Blackjack Assistant \u2014 Compact")
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMinimumSize(400, 360)
        self.resize(440, 380)
        self._build()
        self.apply_settings(settings)
        self.setWindowOpacity(settings.compact_opacity)

    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.root = QFrame()
        self.root.setObjectName("compactRoot")
        self.root.setStyleSheet(
            f"QFrame#compactRoot {{ background: {theme.BG_ALT}; "
            f"border: 1px solid {theme.BORDER_LIGHT}; border-radius: 14px; }}"
        )
        outer.addWidget(self.root)
        layout = QVBoxLayout(self.root)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(8)

        header = QHBoxLayout()
        header.setSpacing(6)
        dot = QLabel("\u25cf")
        dot.setStyleSheet(f"color: {theme.GOLD}; font-size: 8pt;")
        title = QLabel("RADMIR \u00b7 BLACKJACK")
        title.setStyleSheet(
            f"color: {theme.TEXT_MUTED}; font-size: 8pt; font-weight: 800; letter-spacing: 1px;"
        )
        self.round_label = QLabel("R1")
        self.round_label.setObjectName("badge")
        self.pin_button = QPushButton("PIN")
        self.pin_button.setProperty("role", "ghost")
        self.pin_button.setCheckable(True)
        self.pin_button.setToolTip("Toggle always-on-top")
        self.pin_button.setFixedSize(46, 24)
        self.pin_button.setStyleSheet("padding: 0px; font-size: 8pt;")
        self.pin_button.clicked.connect(self._toggle_topmost)
        open_button = QPushButton("\u2197")
        open_button.setProperty("role", "ghost")
        open_button.setToolTip("Open main window")
        open_button.setFixedSize(30, 24)
        open_button.setStyleSheet("padding: 0px; font-size: 13pt;")
        open_button.clicked.connect(self.open_main.emit)
        hide_button = QPushButton("\u00d7")
        hide_button.setProperty("role", "ghost")
        hide_button.setToolTip("Hide compact window")
        hide_button.setFixedSize(30, 24)
        hide_button.setStyleSheet("padding: 0px; font-size: 13pt;")
        hide_button.clicked.connect(self.hide)
        header.addWidget(dot)
        header.addWidget(title)
        header.addWidget(self.round_label)
        header.addStretch(1)
        header.addWidget(self.pin_button)
        header.addWidget(open_button)
        header.addWidget(hide_button)
        layout.addLayout(header)

        # dealer
        dealer_row = QHBoxLayout()
        dealer_row.setSpacing(8)
        dealer_title = QLabel("DEALER")
        dealer_title.setObjectName("sectionTitle")
        dealer_row.addWidget(dealer_title)
        dealer_row.addStretch(1)
        self.dealer_total = QLabel("\u2014")
        self.dealer_total.setObjectName("cardTotal")
        dealer_row.addWidget(self.dealer_total)
        layout.addLayout(dealer_row)
        self.dealer_cards = CardRow(width=42, height=58)
        layout.addWidget(self.dealer_cards)

        # player
        player_row = QHBoxLayout()
        player_row.setSpacing(8)
        player_title = QLabel("PLAYER")
        player_title.setObjectName("sectionTitle")
        player_row.addWidget(player_title)
        player_row.addStretch(1)
        self.player_total = QLabel("\u2014")
        self.player_total.setObjectName("cardTotal")
        player_row.addWidget(self.player_total)
        layout.addLayout(player_row)
        self.player_cards = CardRow(width=42, height=58)
        layout.addWidget(self.player_cards)

        # recommendation
        rec = QFrame()
        rec.setStyleSheet(
            f"QFrame {{ background: {theme.SURFACE}; border: 1px solid {theme.BORDER}; "
            "border-radius: 10px; }}"
        )
        rec_layout = QVBoxLayout(rec)
        rec_layout.setContentsMargins(12, 8, 12, 10)
        rec_layout.setSpacing(2)
        rec_top = QHBoxLayout()
        self.action_label = QLabel("\u2014")
        self.action_label.setStyleSheet(
            f"font-size: 24pt; font-weight: 900; color: {theme.TEXT_DIM}; border: none;"
        )
        rec_top.addWidget(self.action_label)
        rec_top.addStretch(1)
        self.ev_label = QLabel("")
        self.ev_label.setStyleSheet(
            f"font-size: 11pt; font-weight: 800; color: {theme.TEXT}; border: none;"
        )
        rec_top.addWidget(self.ev_label)
        rec_layout.addLayout(rec_top)
        self.detail_label = QLabel("Add cards in the main window.")
        self.detail_label.setStyleSheet(
            f"color: {theme.TEXT_MUTED}; font-size: 8.5pt; border: none;"
        )
        self.detail_label.setWordWrap(True)
        rec_layout.addWidget(self.detail_label)
        layout.addWidget(rec)
        layout.addStretch(1)

        footer = QHBoxLayout()
        footer.setSpacing(6)
        opacity_caption = QLabel("Opacity")
        opacity_caption.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 8pt;")
        self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.opacity_slider.setRange(30, 100)
        self.opacity_slider.setFixedWidth(110)
        self.opacity_slider.valueChanged.connect(self._opacity_slider_changed)
        footer.addWidget(opacity_caption)
        footer.addWidget(self.opacity_slider)
        footer.addStretch(1)
        self.size_grip = QSizeGrip(self)
        footer.addWidget(self.size_grip, 0, Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignRight)
        layout.addLayout(footer)

    # ------------------------------------------------------------------
    def apply_settings(self, settings: AppSettings) -> None:
        self.settings = settings
        self.pin_button.blockSignals(True)
        self.pin_button.setChecked(settings.always_on_top)
        self.pin_button.blockSignals(False)
        self.opacity_slider.blockSignals(True)
        self.opacity_slider.setValue(int(round(settings.compact_opacity * 100)))
        self.opacity_slider.blockSignals(False)
        self.setWindowOpacity(settings.compact_opacity)
        desired = bool(settings.always_on_top)
        current = bool(self.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
        if desired != current:
            self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, desired)
            if self.isVisible():
                self.show()

    def refresh(self, state: GameState) -> None:
        self.round_label.setText(f"R{state.round_number}")
        self.dealer_cards.set_cards(
            state.dealer_cards,
            hole_card=len(state.dealer_cards) == 1,
            placeholders=0 if state.dealer_cards else 1,
        )
        self.player_cards.set_cards(
            state.player_cards,
            placeholders=0 if state.player_cards else 2,
        )
        if state.dealer_cards:
            hv = hand_value(state.dealer_cards)
            self.dealer_total.setText(str(hv.total))
        else:
            self.dealer_total.setText("\u2014")
        if state.player_cards:
            hv = hand_value(state.player_cards)
            self.player_total.setText(str(hv.total))
        else:
            self.player_total.setText("\u2014")

        analysis = state.analysis()
        if analysis is None:
            self.action_label.setText("\u2014")
            self.action_label.setStyleSheet(
                f"font-size: 24pt; font-weight: 900; color: {theme.TEXT_DIM}; border: none;"
            )
            self.ev_label.setText("")
            self.detail_label.setText("Add cards in the main window.")
            return
        recommended = analysis.recommended
        if recommended is None:
            self.action_label.setText("OVER")
            self.action_label.setStyleSheet(
                f"font-size: 24pt; font-weight: 900; color: {theme.TEXT_MUTED}; border: none;"
            )
            self.ev_label.setText("")
            self.detail_label.setText(analysis.explanation)
            return
        color = theme.action_color(recommended)
        self.action_label.setText(recommended)
        self.action_label.setStyleSheet(
            f"font-size: 24pt; font-weight: 900; color: {color}; border: none;"
        )
        self.ev_label.setText(f"{analysis.recommended_ev:+.3f} bets")
        summary = analysis.summary
        win = summary.p_win * 100 if summary else 0.0
        bust = summary.p_bust * 100 if summary else 0.0
        self.detail_label.setText(
            f"Win {win:.1f}%  \u00b7  Bust {bust:.1f}%  \u00b7  "
            f"Dealer bust {analysis.dealer_distribution.bust_probability * 100:.1f}%"
        )

    # ------------------------------------------------------------------
    def _toggle_topmost(self) -> None:
        enabled = self.pin_button.isChecked()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, enabled)
        if self.isVisible():
            self.show()
        self.topmost_changed.emit(enabled)

    def _opacity_slider_changed(self, value: int) -> None:
        opacity = value / 100.0
        self.setWindowOpacity(opacity)
        self.opacity_changed.emit(opacity)

    # ------------------------------------------------------------------
    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        self._drag_offset = None
        event.accept()

    def closeEvent(self, event) -> None:  # noqa: N802
        event.ignore()
        self.hide()
        self.hidden.emit()


__all__ = ["CompactWindow"]
