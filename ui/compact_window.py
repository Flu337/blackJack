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
from i18n import t

from . import theme
from .formatting import localized_explanation
from .localized import LocalizedMixin
from .state import GameState
from .widgets import CardRow


def _total(cards, *, dealer: bool = False, from_split: bool = False) -> str:
    if not cards:
        return "—"
    value = hand_value(cards)
    if value.is_blackjack and not from_split:
        return "BJ"
    if dealer and len(cards) == 1:
        return f"{value.total}+"
    if value.soft:
        return f"{value.total}{t('table.soft_suffix')}"
    return f"{value.total}"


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


class CompactWindow(LocalizedMixin, QWidget):
    open_main = Signal()
    hidden = Signal()
    opacity_changed = Signal(float)
    topmost_changed = Signal(bool)

    def __init__(self, settings: AppSettings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._init_localized()
        self.settings = settings
        self._drag_offset: QPoint | None = None
        self.setWindowTitle(t("compact.window_title"))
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
        brand.addWidget(self.localized_label("compact.brand", "compactTitle"))
        brand.addWidget(self.localized_label("compact.subtitle", "compactSubtitle"))
        header.addLayout(brand)
        self.round_label = QLabel("R01")
        self.round_label.setObjectName("badge")
        header.addWidget(self.round_label)
        header.addStretch(1)
        self.pin_button = QPushButton()
        self.pin_button.setProperty("role", "icon")
        self.pin_button.setCheckable(True)
        self._bind_tip(self.pin_button, "compact.pin_tip")
        self.pin_button.setIcon(_control_icon("pin"))
        self.pin_button.setIconSize(QSize(16, 16))
        self.pin_button.setFixedSize(28, 28)
        self.pin_button.clicked.connect(self._toggle_topmost)
        self.open_button = QPushButton()
        self.open_button.setProperty("role", "icon")
        self._bind_tip(self.open_button, "compact.open_tip")
        self.open_button.setIcon(_control_icon("open"))
        self.open_button.setIconSize(QSize(16, 16))
        self.open_button.setFixedSize(28, 28)
        self.open_button.clicked.connect(self.open_main.emit)
        self.hide_button = QPushButton()
        self.hide_button.setProperty("role", "icon")
        self._bind_tip(self.hide_button, "compact.hide_tip")
        self.hide_button.setIcon(_control_icon("minimize"))
        self.hide_button.setIconSize(QSize(16, 16))
        self.hide_button.setFixedSize(28, 28)
        self.hide_button.clicked.connect(self.hide)
        header.addWidget(self.pin_button)
        header.addWidget(self.open_button)
        header.addWidget(self.hide_button)
        layout.addLayout(header)

        felt = QFrame()
        felt.setObjectName("compactFelt")
        felt_layout = QVBoxLayout(felt)
        felt_layout.setContentsMargins(12, 8, 12, 9)
        felt_layout.setSpacing(3)

        dealer_row = QHBoxLayout()
        dealer_row.addWidget(self.localized_label("table.dealer", "tableRole"))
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
        player_row.addWidget(self.localized_label("table.player", "tableRole"))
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
        action_box.addWidget(
            self.localized_label("compact.recommended", "metricLabel")
        )
        self.action_label = QLabel("—")
        self.action_label.setObjectName("compactAction")
        action_box.addWidget(self.action_label)
        rec_layout.addLayout(action_box)
        rec_layout.addStretch(1)
        info = QVBoxLayout()
        info.setSpacing(0)
        self.ev_label = QLabel("")
        self.ev_label.setObjectName("compactEv")
        self.ev_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.detail_label = QLabel(t("compact.add_cards"))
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
        footer.addWidget(self.localized_label("compact.opacity", "metricLabel"))
        self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.opacity_slider.setRange(30, 100)
        self.opacity_slider.setFixedWidth(105)
        self.opacity_slider.valueChanged.connect(self._opacity_slider_changed)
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
        self._last_state = state
        round_text = f"R{state.round_number:02d}"
        if len(state.hands) > 1 or state.tracked_play:
            round_text += " · " + t(
                "compact.hand_indicator",
                n=max(0, state.active_hand_index) + 1,
                total=len(state.hands),
            )
        self.round_label.setText(round_text)
        self.dealer_cards.set_cards(
            state.dealer_cards,
            hole_card=len(state.dealer_cards) == 1,
            placeholders=0 if state.dealer_cards else 1,
        )
        active = state.active_hand
        cards = active.cards if active is not None else state.player_cards
        placeholders = 2
        if cards:
            placeholders = 1 if active is not None and active.is_waiting else 0
        self.player_cards.set_cards(cards, placeholders=placeholders)
        self.dealer_total.setText(_total(state.dealer_cards, dealer=True))
        self.player_total.setText(
            _total(cards, from_split=active.from_split if active is not None else False)
        )

        analysis = state.analysis()
        if analysis is None:
            if state.tracked_play and active is not None and active.is_waiting:
                key = {
                    "DOUBLE": "table.hand_waiting_double",
                    "HIT": "table.hand_waiting_hit",
                    "DEAL": "table.hand_waiting_split",
                }.get(active.pending_action or "", "table.hand_waiting_hit")
                self.action_label.setText(t("compact.waiting"))
                self.action_label.setStyleSheet(f"color: {theme.TEXT_MUTED};")
                self.ev_label.setText("")
                self.detail_label.setText(t(key))
                return
            if state.tracked_play and active is not None and active.is_complete:
                self.action_label.setText(t("compact.complete"))
                self.action_label.setStyleSheet(f"color: {theme.TEXT_MUTED};")
                self.ev_label.setText("")
                if active.is_double_complete:
                    self.detail_label.setText(
                        t("table.double_complete_explanation")
                    )
                else:
                    self.detail_label.setText(
                        t("compact.round_complete")
                        if state.all_hands_complete
                        else t("table.hand_complete_hint")
                    )
                return
            self.action_label.setText("—")
            self.action_label.setStyleSheet("")
            self.ev_label.setText("")
            self.detail_label.setText(t("compact.add_cards"))
            return
        recommended = analysis.recommended
        if recommended is None:
            self.action_label.setText(t("compact.round_over"))
            self.action_label.setStyleSheet(f"color: {theme.TEXT_MUTED};")
            self.ev_label.setText("")
            self.detail_label.setText(localized_explanation(analysis))
            return
        self.action_label.setText(recommended)
        self.action_label.setStyleSheet(f"color: {theme.action_color(recommended)};")
        self.ev_label.setText(t("compact.ev", ev=analysis.recommended_ev))
        summary = analysis.summary
        if summary:
            key = (
                "compact.win_bust_approx"
                if analysis.summary_approximate
                else "compact.win_bust"
            )
            self.detail_label.setText(
                t(
                    key,
                    win=f"{summary.p_win * 100:.1f}",
                    bust=f"{summary.p_bust * 100:.1f}",
                )
            )
        else:
            self.detail_label.setText(localized_explanation(analysis))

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

    def retranslate(self) -> None:
        self.retranslate_registered()
        self.setWindowTitle(t("compact.window_title"))
        accessible = {
            self.pin_button: t("compact.always_on_top"),
            self.open_button: t("compact.open_tip"),
            self.hide_button: t("compact.hide_tip"),
        }
        for widget, name in accessible.items():
            widget.setAccessibleName(name)
        if self._last_state is not None:
            self.refresh(self._last_state)

    _last_state = None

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
