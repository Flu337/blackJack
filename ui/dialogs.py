"""Dialogs for ending a round and confirming destructive actions."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from engine.analysis import settled_result
from engine.hand import hand_value
from i18n import t

from . import theme
from .formatting import hand_label, outcome_label
from .widgets import Divider


class EndRoundDialog(QDialog):
    """Collects outcome, bet and notes, then lets the caller persist the round."""

    def __init__(self, state, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.state = state
        self.setWindowTitle(t("end.window_title"))
        self.setMinimumWidth(520)
        self.result: dict | None = None

        player = hand_value(state.player_cards)
        dealer = hand_value(state.dealer_cards) if state.dealer_cards else None
        auto = settled_result(
            state.player_cards,
            state.dealer_cards,
            state.settings.rules,
            state.settings.bet,
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)

        title = QLabel(t("end.title"))
        title.setObjectName("pageTitle")
        title.setStyleSheet("font-size: 16pt;")
        layout.addWidget(title)
        subtitle = QLabel(t("end.subtitle"))
        subtitle.setObjectName("pageSubtitle")
        layout.addWidget(subtitle)

        info = QFrame()
        info.setObjectName("panel")
        info_layout = QGridLayout(info)
        info_layout.setContentsMargins(16, 12, 16, 12)
        info_layout.setHorizontalSpacing(18)
        info_layout.setVerticalSpacing(6)
        info_layout.addWidget(QLabel(t("end.player")), 0, 0)
        info_layout.addWidget(
            QLabel(" ".join(c.rank for c in state.player_cards) or "—"), 0, 1
        )
        info_layout.addWidget(QLabel(t("end.dealer")), 0, 2)
        info_layout.addWidget(
            QLabel(" ".join(c.rank for c in state.dealer_cards) or t("common.not_entered")),
            0,
            3,
        )
        info_layout.addWidget(QLabel(t("end.total")), 1, 0)
        info_layout.addWidget(QLabel(hand_label(player)), 1, 1)
        info_layout.addWidget(QLabel(t("end.dealer_total")), 1, 2)
        info_layout.addWidget(QLabel(hand_label(dealer) if dealer else "—"), 1, 3)
        info_layout.setColumnStretch(1, 1)
        info_layout.setColumnStretch(3, 1)
        layout.addWidget(info)

        outcome_title = QLabel(t("end.result"))
        outcome_title.setObjectName("sectionTitle")
        layout.addWidget(outcome_title)
        outcome_row = QHBoxLayout()
        self.outcome_group = QButtonGroup(self)
        outcomes = [
            ("win", t("end.win"), theme.GREEN),
            ("loss", t("end.loss"), theme.RED),
            ("push", t("end.push"), theme.GOLD),
            ("surrender", t("end.surrender"), theme.TEXT_MUTED),
        ]
        auto_outcome = auto[0] if auto else None
        for key, label, color in outcomes:
            button = QPushButton(label)
            button.setProperty("role", "action")
            button.setProperty("outcome", key)
            button.setCheckable(True)
            button.setStyleSheet(f"QPushButton {{ color: {color}; }}")
            if auto_outcome == key:
                button.setChecked(True)
            button.clicked.connect(self._update_preview)
            self.outcome_group.addButton(button)
            outcome_row.addWidget(button)
        if auto_outcome is None:
            self.outcome_group.buttons()[0].setChecked(True)
        layout.addLayout(outcome_row)

        form = QGridLayout()
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(10)
        form.addWidget(QLabel(t("end.action_taken")), 0, 0)
        self.action_combo = QComboBox()
        analysis = state.analysis()
        available = analysis.available_actions if analysis else []
        chosen = state.effective_action()
        if available:
            for action in available:
                self.action_combo.addItem(action)
            if chosen in available:
                self.action_combo.setCurrentText(chosen)
        else:
            self.action_combo.addItem(chosen or t("common.unknown"))
        form.addWidget(self.action_combo, 0, 1)
        form.addWidget(QLabel(t("end.bet")), 1, 0)
        self.bet_spin = QDoubleSpinBox()
        self.bet_spin.setRange(0.01, 1_000_000.0)
        self.bet_spin.setDecimals(2)
        self.bet_spin.setPrefix("$ ")
        self.bet_spin.setValue(max(0.01, float(state.settings.bet)))
        self.bet_spin.valueChanged.connect(self._update_preview)
        form.addWidget(self.bet_spin, 1, 1)
        form.addWidget(QLabel(t("end.note")), 2, 0)
        self.notes_edit = QLineEdit()
        self.notes_edit.setPlaceholderText(t("end.note_placeholder"))
        form.addWidget(self.notes_edit, 2, 1)
        form.setColumnStretch(1, 1)
        layout.addLayout(form)

        self.detected = QLabel("")
        self.detected.setObjectName("hint")
        self.detected.setWordWrap(True)
        if auto:
            self.detected.setText(
                t(
                    "end.detected",
                    outcome=outcome_label(auto[0]),
                    net=auto[1],
                )
            )
        else:
            self.detected.setText(t("end.incomplete"))
        layout.addWidget(self.detected)

        layout.addWidget(Divider())
        net_row = QHBoxLayout()
        net_row.addWidget(QLabel(t("end.net")))
        self.net_label = QLabel("")
        self.net_label.setStyleSheet(
            f"font-size: 15pt; font-weight: 800; color: {theme.GOLD};"
        )
        net_row.addWidget(self.net_label)
        net_row.addStretch(1)
        layout.addLayout(net_row)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton(t("common.cancel"))
        cancel.clicked.connect(self.reject)
        save = QPushButton(t("end.save"))
        save.setProperty("role", "primary")
        save.clicked.connect(self._accept)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addLayout(buttons)
        self._update_preview()

    # ------------------------------------------------------------------
    def _selected_outcome(self) -> str:
        button = self.outcome_group.checkedButton()
        if button is None:
            return "push"
        return str(button.property("outcome") or "push")

    def _compute_net(self, outcome: str, bet: float) -> float:
        auto = settled_result(
            self.state.player_cards,
            self.state.dealer_cards,
            self.state.settings.rules,
            bet,
        )
        if auto is not None and auto[0] == outcome:
            return auto[1]
        if outcome == "surrender":
            return -bet * self.state.settings.rules.surrender_fraction
        if outcome == "win":
            player = hand_value(self.state.player_cards)
            payout = (
                self.state.settings.rules.blackjack_payout
                if player.is_blackjack
                else 1.0
            )
            return bet * payout
        if outcome == "loss":
            return -bet
        return 0.0

    def _update_preview(self) -> None:
        outcome = self._selected_outcome()
        net = self._compute_net(outcome, self.bet_spin.value())
        color = theme.GREEN if net > 0 else theme.RED if net < 0 else theme.GOLD
        self.net_label.setText(f"{net:+.2f}")
        self.net_label.setStyleSheet(
            f"font-size: 15pt; font-weight: 800; color: {color};"
        )

    def _accept(self) -> None:
        outcome = self._selected_outcome()
        bet = float(self.bet_spin.value())
        self.result = {
            "outcome": outcome,
            "bet": bet,
            "net": self._compute_net(outcome, bet),
            "action": self.action_combo.currentText(),
            "notes": self.notes_edit.text().strip(),
        }
        self.accept()


__all__ = ["EndRoundDialog"]
