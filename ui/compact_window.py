"""Frameless always-on-top compact overlay with real card graphics."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QMouseEvent, QPainter, QPen, QPixmap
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


def _total(cards, *, dealer: bool = False) -> str:
    if not cards:
        return "—"
    value = hand_value(cards)
    if value.is_blackjack:
        return "BJ"
    if dealer and len(cards) == 1:
        return f"{value.total}+"
    return f"{value.total}{'s' if value.soft else ''}"


def _control_icon(kind: str) -> QIcon:
    """Small line icons for the frameless compact header."""
    pixmap = QPixmap(18, 18)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(theme.ACCENT), 1.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    if kind == "pin":
        painter.drawLine(9, 3, 9, 8)
        painter.drawLine(6, 5, 12, 5)
        painter.drawLine(7, 8, 11, 8)
        painter.drawLine(9, 8, 9, 15)
    elif kind == "open":
        painter.drawRect(3, 4, 12, 11)
        painter.drawLine(3, 7, 15, 7)
        painter.drawLine(6, 10, 10, 10)
    else:
        painter.drawLine(4, 13, 14, 13)
    painter.end()
    return QIcon(pixmap)


class CompactWindow(QWidget):
    open_main = Signal()
    hidden = Signal()
    opacity_changed = Signal(float)
    topmost_changed = Signal(bool)

    def __init__(self, settings: AppSettings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.settings = settings
        self._drag_offset: QPoint | None = None
        self.setWindowTitle("Blackjack Assistant — Compact")
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMinimumSize(430, 365)
        self.resize(470, 420)
        self._build()
        self.apply_settings(settings)
        self.setWindowOpacity(settings.compact_opacity)

    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.root = QFrame()
        self.root.setObjectName("compactRoot")
        outer.addWidget(self.root)
        layout = QVBoxLayout(self.root)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(8)

        header = QHBoxLayout()
        header.setSpacing(6)
        brand = QVBoxLayout()
        brand.setSpacing(0)
        title = QLabel("BLACKJACK")
        title.setObjectName("compactTitle")
        subtitle = QLabel("RADMIR RP · ASSISTANT")
        subtitle.setObjectName("compactSubtitle")
        brand.addWidget(title)
        brand.addWidget(subtitle)
        header.addLayout(brand)
        self.round_label = QLabel("R01")
        self.round_label.setObjectName("badge")
        header.addWidget(self.round_label)
        header.addStretch(1)
        self.pin_button = QPushButton()
        self.pin_button.setProperty("role", "icon")
        self.pin_button.setCheckable(True)
        self.pin_button.setToolTip("Toggle always-on-top")
        self.pin_button.setAccessibleName("Always on top")
        self.pin_button.setIcon(_control_icon("pin"))
        self.pin_button.setIconSize(QSize(16, 16))
        self.pin_button.setFixedSize(28, 28)
        self.pin_button.clicked.connect(self._toggle_topmost)
        open_button = QPushButton()
        open_button.setProperty("role", "icon")
        open_button.setToolTip("Open main window")
        open_button.setAccessibleName("Open main window")
        open_button.setIcon(_control_icon("open"))
        open_button.setIconSize(QSize(16, 16))
        open_button.setFixedSize(28, 28)
        open_button.clicked.connect(self.open_main.emit)
        hide_button = QPushButton()
        hide_button.setProperty("role", "icon")
        hide_button.setToolTip("Hide compact window")
        hide_button.setAccessibleName("Hide compact window")
        hide_button.setIcon(_control_icon("minimize"))
        hide_button.setIconSize(QSize(16, 16))
        hide_button.setFixedSize(28, 28)
        hide_button.clicked.connect(self.hide)
        header.addWidget(self.pin_button)
        header.addWidget(open_button)
        header.addWidget(hide_button)
        layout.addLayout(header)

        felt = QFrame()
        felt.setObjectName("compactFelt")
        felt_layout = QVBoxLayout(felt)
        felt_layout.setContentsMargins(12, 8, 12, 9)
        felt_layout.setSpacing(3)

        dealer_row = QHBoxLayout()
        dealer_title = QLabel("DEALER")
        dealer_title.setObjectName("tableRole")
        dealer_row.addWidget(dealer_title)
        dealer_row.addStretch(1)
        self.dealer_total = QLabel("—")
        self.dealer_total.setObjectName("cardTotal")
        dealer_row.addWidget(self.dealer_total)
        felt_layout.addLayout(dealer_row)
        self.dealer_cards = CardRow(width=52, height=73)
        felt_layout.addWidget(self.dealer_cards)

        divider = QFrame()
        divider.setObjectName("feltRule")
        divider.setFixedHeight(1)
        felt_layout.addWidget(divider)

        player_row = QHBoxLayout()
        player_title = QLabel("PLAYER")
        player_title.setObjectName("tableRole")
        player_row.addWidget(player_title)
        player_row.addStretch(1)
        self.player_total = QLabel("—")
        self.player_total.setObjectName("cardTotal")
        player_row.addWidget(self.player_total)
        felt_layout.addLayout(player_row)
        self.player_cards = CardRow(width=52, height=73)
        felt_layout.addWidget(self.player_cards)
        layout.addWidget(felt)

        rec = QFrame()
        rec.setObjectName("compactRec")
        rec_layout = QHBoxLayout(rec)
        rec_layout.setContentsMargins(12, 7, 12, 8)
        rec_layout.setSpacing(10)
        action_box = QVBoxLayout()
        action_box.setSpacing(0)
        caption = QLabel("RECOMMENDED")
        caption.setObjectName("metricLabel")
        self.action_label = QLabel("—")
        self.action_label.setObjectName("compactAction")
        action_box.addWidget(caption)
        action_box.addWidget(self.action_label)
        rec_layout.addLayout(action_box)
        rec_layout.addStretch(1)
        info = QVBoxLayout()
        info.setSpacing(0)
        self.ev_label = QLabel("")
        self.ev_label.setObjectName("compactEv")
        self.ev_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.detail_label = QLabel("Add cards in the main window.")
        self.detail_label.setObjectName("compactDetail")
        self.detail_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.detail_label.setWordWrap(True)
        info.addWidget(self.ev_label)
        info.addWidget(self.detail_label)
        rec_layout.addLayout(info, 1)
        layout.addWidget(rec)
        layout.addStretch(1)

        footer = QHBoxLayout()
        footer.setSpacing(6)
        opacity_caption = QLabel("OPACITY")
        opacity_caption.setObjectName("metricLabel")
        self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.opacity_slider.setRange(30, 100)
        self.opacity_slider.setFixedWidth(105)
        self.opacity_slider.valueChanged.connect(self._opacity_slider_changed)
        footer.addWidget(opacity_caption)
        footer.addWidget(self.opacity_slider)
        footer.addStretch(1)
        self.size_grip = QSizeGrip(self)
        footer.addWidget(
            self.size_grip,
            0,
            Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignRight,
        )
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
        self.round_label.setText(f"R{state.round_number:02d}")
        self.dealer_cards.set_cards(
            state.dealer_cards,
            hole_card=len(state.dealer_cards) == 1,
            placeholders=0 if state.dealer_cards else 1,
        )
        self.player_cards.set_cards(
            state.player_cards,
            placeholders=0 if state.player_cards else 2,
        )
        self.dealer_total.setText(_total(state.dealer_cards, dealer=True))
        self.player_total.setText(_total(state.player_cards))

        analysis = state.analysis()
        if analysis is None:
            self.action_label.setText("—")
            self.action_label.setStyleSheet("")
            self.ev_label.setText("")
            self.detail_label.setText("Add cards in the main window.")
            return
        recommended = analysis.recommended
        if recommended is None:
            self.action_label.setText("ROUND OVER")
            self.action_label.setStyleSheet(f"color: {theme.TEXT_MUTED};")
            self.ev_label.setText("")
            self.detail_label.setText(analysis.explanation)
            return
        self.action_label.setText(recommended)
        self.action_label.setStyleSheet(f"color: {theme.action_color(recommended)};")
        self.ev_label.setText(f"{analysis.recommended_ev:+.3f} bets")
        summary = analysis.summary
        self.detail_label.setText(
            f"Win {summary.p_win * 100:.1f}% · Bust {summary.p_bust * 100:.1f}%"
            if summary
            else analysis.explanation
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
