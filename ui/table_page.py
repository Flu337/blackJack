"""Blackjack table page: felt surface, real cards, input, recommendation."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QDialog,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from engine.hand import hand_value

from . import theme
from .card_assets import RANKS, SUITS, SUIT_LABELS, suit_icon
from .dialogs import EndRoundDialog
from .mc_dialog import MonteCarloDialog
from .state import GameState
from .widgets import CardRow, Divider, ProbabilityBar

RANK_BUTTONS = ("2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A")
ACTIONS = ("HIT", "STAND", "DOUBLE", "SPLIT", "SURRENDER")


def _pct(value: float | None) -> str:
    return "—" if value is None else f"{value * 100:.1f}%"


def _ev(value: float | None) -> str:
    return "—" if value is None else f"{value:+.3f}"


def _hand_caption(cards, *, dealer: bool = False) -> str:
    if not cards:
        return "—"
    hand = hand_value(cards)
    if hand.is_blackjack:
        return "BLACKJACK"
    if dealer and len(cards) == 1:
        return f"{hand.total} + ?"
    soft = " soft" if hand.soft else ""
    return f"{hand.total}{soft}"


class FeltTable(QFrame):
    """Flat felt table with a restrained brass inlay."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("tableFelt")
        self.setMinimumHeight(365)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

    def paintEvent(self, event) -> None:  # noqa: N802
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QColor, QPainter, QPen

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.8, 0.8, -0.8, -0.8)
        painter.setPen(QPen(QColor("#36594e"), 1.2))
        painter.setBrush(QColor(theme.FELT))
        painter.drawRoundedRect(rect, 14, 14)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(200, 165, 98, 58), 1.0))
        painter.drawRoundedRect(rect.adjusted(11, 11, -11, -11), 9, 9)
        painter.end()


class TablePage(QWidget):
    settings_changed = Signal()

    def __init__(
        self,
        state: GameState,
        settings,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.state = state
        self.settings = settings
        self.analysis = None
        self._suit = "spades"
        self._suit_buttons: dict[str, QPushButton] = {}
        self.metric_values: dict[str, QLabel] = {}
        self.action_buttons: dict[str, QPushButton] = {}
        self._build()
        self.state.changed.connect(self.refresh)
        self.refresh()

    # ------------------------------------------------------------------
    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        outer.addWidget(scroll)

        content = QWidget()
        scroll.setWidget(content)
        root = QVBoxLayout(content)
        root.setContentsMargins(22, 18, 22, 22)
        root.setSpacing(14)

        root.addLayout(self._header())

        body = QHBoxLayout()
        body.setSpacing(16)
        left = QVBoxLayout()
        left.setSpacing(12)
        left.addWidget(self._build_table(), 1)
        left.addWidget(self._build_entry())
        body.addLayout(left, 1)

        right = self._build_side_panel()
        right.setFixedWidth(348)
        body.addWidget(right)
        root.addLayout(body, 1)

    def _header(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(10)
        text = QVBoxLayout()
        text.setSpacing(1)
        title = QLabel("Blackjack table")
        title.setObjectName("pageTitle")
        subtitle = QLabel("RADMIR RP · independent draws · manual card entry")
        subtitle.setObjectName("pageSubtitle")
        text.addWidget(title)
        text.addWidget(subtitle)
        row.addLayout(text)
        row.addStretch(1)

        self.round_badge = QLabel("ROUND 1")
        self.round_badge.setObjectName("badge")
        self.rules_badge = QLabel("")
        self.rules_badge.setObjectName("badge")
        row.addWidget(self.round_badge)
        row.addWidget(self.rules_badge)
        return row

    def _build_table(self) -> QWidget:
        table = FeltTable()
        layout = QVBoxLayout(table)
        layout.setContentsMargins(24, 15, 24, 17)
        layout.setSpacing(4)

        dealer_head = QHBoxLayout()
        dealer_label = QLabel("DEALER")
        dealer_label.setObjectName("tableRole")
        self.dealer_total = QLabel("—")
        self.dealer_total.setObjectName("cardTotal")
        dealer_head.addWidget(dealer_label)
        dealer_head.addStretch(1)
        dealer_head.addWidget(self.dealer_total)
        layout.addLayout(dealer_head)

        self.dealer_cards = CardRow(width=86, height=120)
        layout.addWidget(self.dealer_cards)
        self.dealer_hint = QLabel("Dealer upcard")
        self.dealer_hint.setObjectName("tableHint")
        self.dealer_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.dealer_hint)

        middle = QHBoxLayout()
        middle.setContentsMargins(0, 2, 0, 2)
        left_rule = QFrame()
        left_rule.setObjectName("feltRule")
        left_rule.setFixedHeight(1)
        right_rule = QFrame()
        right_rule.setObjectName("feltRule")
        right_rule.setFixedHeight(1)
        centre = QVBoxLayout()
        centre.setSpacing(0)
        mark = QLabel("BLACKJACK PAYS 3:2")
        mark.setObjectName("tableRule")
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        rule = QLabel("DEALER STANDS ON SOFT 17")
        rule.setObjectName("tableSubRule")
        rule.setAlignment(Qt.AlignmentFlag.AlignCenter)
        centre.addWidget(mark)
        centre.addWidget(rule)
        middle.addWidget(left_rule, 1)
        middle.addLayout(centre)
        middle.addWidget(right_rule, 1)
        layout.addLayout(middle)

        player_head = QHBoxLayout()
        player_label = QLabel("PLAYER")
        player_label.setObjectName("tableRole")
        self.player_total = QLabel("—")
        self.player_total.setObjectName("cardTotal")
        player_head.addWidget(player_label)
        player_head.addStretch(1)
        player_head.addWidget(self.player_total)
        layout.addLayout(player_head)

        self.player_cards = CardRow(width=86, height=120)
        layout.addWidget(self.player_cards)
        self.player_hint = QLabel("Add your first two cards")
        self.player_hint.setObjectName("tableHint")
        self.player_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.player_hint)
        return table

    def _build_entry(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("entryPanel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(14, 11, 14, 12)
        layout.setSpacing(7)

        top = QHBoxLayout()
        top.setSpacing(8)
        deal_to = QLabel("DEAL TO")
        deal_to.setObjectName("fieldLabel")
        top.addWidget(deal_to)

        self.player_target = QPushButton("Player")
        self.dealer_target = QPushButton("Dealer")
        target_group = QButtonGroup(self)
        target_group.setExclusive(True)
        for button in (self.player_target, self.dealer_target):
            button.setCheckable(True)
            button.setProperty("role", "target")
            button.setFixedHeight(28)
            target_group.addButton(button)
            top.addWidget(button)
        self.player_target.clicked.connect(lambda: self._set_target("player"))
        self.dealer_target.clicked.connect(lambda: self._set_target("dealer"))
        self.player_target.setChecked(True)

        divider = QFrame()
        divider.setObjectName("vline")
        divider.setFixedWidth(1)
        divider.setFixedHeight(24)
        top.addSpacing(3)
        top.addWidget(divider)
        top.addSpacing(3)

        suit_label = QLabel("SUIT")
        suit_label.setObjectName("fieldLabel")
        top.addWidget(suit_label)

        self.auto_suit = QCheckBox("Auto suit")
        self.auto_suit.setChecked(True)
        self.auto_suit.setToolTip("Assign a suit automatically; suits never affect the maths.")
        self.auto_suit.toggled.connect(self._auto_suit_changed)
        top.addWidget(self.auto_suit)

        self.suit_group = QButtonGroup(self)
        self.suit_group.setExclusive(True)
        for suit in SUITS:
            button = QPushButton()
            button.setCheckable(True)
            button.setFixedSize(35, 30)
            button.setIcon(suit_icon(suit, 18))
            button.setIconSize(QSize(18, 18))
            button.setProperty("role", "suit")
            button.setToolTip(SUIT_LABELS[suit])
            button.setAccessibleName(SUIT_LABELS[suit])
            button.clicked.connect(lambda _checked=False, s=suit: self._choose_suit(s))
            self.suit_group.addButton(button)
            self._suit_buttons[suit] = button
            top.addWidget(button)
        self._suit_buttons["spades"].setChecked(True)

        self._auto_suit_changed(True)
        top.addStretch(1)

        undo = QPushButton("Undo")
        undo.setProperty("role", "ghost")
        undo.setToolTip("Remove the last entered card (Ctrl+Z)")
        undo.clicked.connect(self.state.undo)
        clear = QPushButton("Clear")
        clear.setProperty("role", "ghost")
        clear.clicked.connect(self.state.clear_cards)
        top.addWidget(undo)
        top.addWidget(clear)
        layout.addLayout(top)

        rank_row = QHBoxLayout()
        rank_row.setSpacing(5)
        for rank in RANK_BUTTONS:
            button = QPushButton(rank)
            button.setProperty("role", "rank")
            button.setMinimumWidth(34)
            button.setFixedHeight(34)
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            button.setToolTip(f"Add {rank} to the selected hand")
            button.clicked.connect(lambda _checked=False, r=rank: self._add_card(r))
            rank_row.addWidget(button)
        layout.addLayout(rank_row)

        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        bet_label = QLabel("BET")
        bet_label.setObjectName("fieldLabel")
        bottom.addWidget(bet_label)
        self.bet_spin = QDoubleSpinBox()
        self.bet_spin.setRange(0.01, 1_000_000.0)
        self.bet_spin.setDecimals(2)
        self.bet_spin.setSingleStep(1.0)
        self.bet_spin.setPrefix("$ ")
        self.bet_spin.setFixedWidth(106)
        self.bet_spin.setValue(max(0.01, float(self.settings.bet)))
        self.bet_spin.valueChanged.connect(self._bet_changed)
        bottom.addWidget(self.bet_spin)

        self.target_hint = QLabel("")
        self.target_hint.setObjectName("fieldHint")
        bottom.addWidget(self.target_hint)
        bottom.addStretch(1)

        new_round = QPushButton("New round")
        new_round.setProperty("role", "ghost")
        new_round.clicked.connect(self.state.new_round)
        bottom.addWidget(new_round)
        self.end_round = QPushButton("End round")
        self.end_round.setProperty("role", "primary")
        self.end_round.clicked.connect(self._end_round)
        bottom.addWidget(self.end_round)
        layout.addLayout(bottom)
        return panel

    def _build_side_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        recommendation = QFrame()
        recommendation.setObjectName("recommendationPanel")
        rec = QVBoxLayout(recommendation)
        rec.setContentsMargins(14, 12, 14, 12)
        rec.setSpacing(5)

        rec_head = QHBoxLayout()
        rec_title = QLabel("RECOMMENDATION")
        rec_title.setObjectName("sectionTitle")
        self.rec_badge = QLabel("WAITING")
        self.rec_badge.setObjectName("badge")
        rec_head.addWidget(rec_title)
        rec_head.addStretch(1)
        rec_head.addWidget(self.rec_badge)
        rec.addLayout(rec_head)

        action_row = QHBoxLayout()
        action_row.setSpacing(8)
        self.action_label = QLabel("—")
        self.action_label.setObjectName("hugeAction")
        self.action_label.setMinimumWidth(150)
        action_row.addWidget(self.action_label, 1)
        ev_box = QVBoxLayout()
        ev_box.setSpacing(0)
        ev_caption = QLabel("EXPECTED VALUE")
        ev_caption.setObjectName("metricLabel")
        self.ev_label = QLabel("—")
        self.ev_label.setObjectName("evBig")
        ev_box.addWidget(ev_caption, 0, Qt.AlignmentFlag.AlignRight)
        ev_box.addWidget(self.ev_label, 0, Qt.AlignmentFlag.AlignRight)
        action_row.addLayout(ev_box)
        rec.addLayout(action_row)

        divider = Divider()
        rec.addWidget(divider)

        metrics = QGridLayout()
        metrics.setContentsMargins(0, 0, 0, 0)
        metrics.setHorizontalSpacing(10)
        metrics.setVerticalSpacing(5)
        for index, (key, title) in enumerate(
            (
                ("win", "WIN"),
                ("loss", "LOSS"),
                ("push", "PUSH"),
                ("bust", "BUST"),
            )
        ):
            cell = QVBoxLayout()
            cell.setSpacing(0)
            value = QLabel("—")
            value.setObjectName("metricValue")
            caption = QLabel(title)
            caption.setObjectName("metricLabel")
            cell.addWidget(value)
            cell.addWidget(caption)
            metrics.addLayout(cell, index // 2, index % 2)
            self.metric_values[key] = value
        rec.addLayout(metrics)

        self.summary_label = QLabel("")
        self.summary_label.setObjectName("smallHint")
        self.summary_label.setWordWrap(True)
        rec.addWidget(self.summary_label)
        layout.addWidget(recommendation)

        action_frame = QFrame()
        action_frame.setObjectName("panel")
        action_layout = QVBoxLayout(action_frame)
        action_layout.setContentsMargins(12, 10, 12, 11)
        action_layout.setSpacing(7)
        action_title = QLabel("ACTIONS · EXPECTED VALUE")
        action_title.setObjectName("sectionTitle")
        action_layout.addWidget(action_title)
        action_row_buttons = QHBoxLayout()
        action_row_buttons.setSpacing(4)
        for action in ACTIONS:
            button = QPushButton(action)
            button.setCheckable(True)
            button.setAutoExclusive(False)
            button.setProperty("role", "action")
            button.setProperty("action", action)
            button.setMinimumHeight(48)
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            button.clicked.connect(lambda _checked=False, a=action: self._select_action(a))
            action_row_buttons.addWidget(button)
            self.action_buttons[action] = button
        action_layout.addLayout(action_row_buttons)
        layout.addWidget(action_frame)

        probability_frame = QFrame()
        probability_frame.setObjectName("panel")
        probability_layout = QVBoxLayout(probability_frame)
        probability_layout.setContentsMargins(12, 10, 12, 11)
        probability_layout.setSpacing(5)
        probability_title = QHBoxLayout()
        prob_title = QLabel("PROBABILITY")
        prob_title.setObjectName("sectionTitle")
        self.prob_context = QLabel("—")
        self.prob_context.setObjectName("fieldHint")
        self.prob_context.setAlignment(Qt.AlignmentFlag.AlignRight)
        probability_title.addWidget(prob_title)
        probability_title.addStretch(1)
        probability_title.addWidget(self.prob_context)
        probability_layout.addLayout(probability_title)

        self.bars = {
            "win": ProbabilityBar("Win", theme.GREEN),
            "loss": ProbabilityBar("Loss", theme.RED),
            "push": ProbabilityBar("Push", theme.TEXT_MUTED),
            "bust": ProbabilityBar("Bust", theme.GOLD),
            "dealer_bust": ProbabilityBar("Dealer bust", theme.CYAN),
        }
        for bar in self.bars.values():
            probability_layout.addWidget(bar)
        self.reach_label = QLabel("Player final: -")
        self.reach_label.setObjectName("smallHint")
        self.reach_label.setWordWrap(True)
        probability_layout.addWidget(self.reach_label)
        self.dealer_dist_label = QLabel("Dealer: -")
        self.dealer_dist_label.setObjectName("smallHint")
        self.dealer_dist_label.setWordWrap(True)
        probability_layout.addWidget(self.dealer_dist_label)
        layout.addWidget(probability_frame)

        bottom = QHBoxLayout()
        self.mc_button = QPushButton("Monte Carlo")
        self.mc_button.setProperty("role", "ghost")
        self.mc_button.setToolTip("Compare the exact values with an independent-draw simulation")
        self.mc_button.clicked.connect(self._simulate)
        self.prob_note = QLabel("Suits are visual only.")
        self.prob_note.setObjectName("fieldHint")
        bottom.addWidget(self.mc_button)
        bottom.addStretch(1)
        bottom.addWidget(self.prob_note)
        layout.addLayout(bottom)
        self.rec_note = QLabel("")
        self.rec_note.setObjectName("smallHint")
        self.rec_note.setWordWrap(True)
        layout.addWidget(self.rec_note)
        layout.addStretch(1)
        return panel

    # ------------------------------------------------------------------
    def _set_target(self, target: str) -> None:
        self.state.set_target(target)

    def _choose_suit(self, suit: str) -> None:
        self._suit = suit
        self._suit_buttons[suit].setChecked(True)
        if self.auto_suit.isChecked():
            self.auto_suit.setChecked(False)

    def _auto_suit_changed(self, enabled: bool) -> None:
        for button in self._suit_buttons.values():
            button.setEnabled(True)
        self.auto_suit.setToolTip(
            "A suit is assigned automatically; suits never affect the maths."
            if enabled
            else "Choose a suit for newly entered cards."
        )

    def _add_card(self, rank: str) -> None:
        suit = None if self.auto_suit.isChecked() else self._suit
        self.state.add_card(rank, suit)

    def _bet_changed(self, value: float) -> None:
        self.settings.bet = float(value)
        self.settings_changed.emit()

    def _select_action(self, action: str) -> None:
        self.state.select_action(action)

    def _end_round(self) -> None:
        if not self.state.player_cards:
            QMessageBox.information(
                self, "End round", "Add player cards before ending the round."
            )
            return
        dialog = EndRoundDialog(self.state, self)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.result:
            data = dialog.result
            self.bet_spin.blockSignals(True)
            self.bet_spin.setValue(max(0.01, data["bet"]))
            self.bet_spin.blockSignals(False)
            self.settings.bet = float(data["bet"])
            self.state.selected_action = data["action"] or self.state.selected_action
            self.state.record_round(
                data["outcome"],
                data["bet"],
                notes=data["notes"],
                net=data["net"],
            )
            self.settings_changed.emit()

    def _simulate(self) -> None:
        if self.analysis is None:
            QMessageBox.information(
                self,
                "Monte Carlo",
                "Enter the dealer upcard and at least one player card first.",
            )
            return
        dialog = MonteCarloDialog(self.analysis, self.state, self.settings, self)
        dialog.exec()
        if self.settings.mc_samples:
            self.settings_changed.emit()

    # ------------------------------------------------------------------
    def refresh(self) -> None:
        settings = self.state.settings
        self.settings = settings
        rules = settings.rules
        self.rules_badge.setText(self._rules_caption())
        self.rules_badge.setToolTip(rules.describe())
        self.round_badge.setText(f"ROUND {self.state.round_number}")
        self.player_target.setChecked(self.state.target == "player")
        self.dealer_target.setChecked(self.state.target == "dealer")
        self.target_hint.setText(
            "Cards go to the player hand."
            if self.state.target == "player"
            else "Cards go to the dealer hand."
        )
        if abs(self.bet_spin.value() - settings.bet) > 1e-9:
            self.bet_spin.blockSignals(True)
            self.bet_spin.setValue(max(0.01, float(settings.bet)))
            self.bet_spin.blockSignals(False)

        self.dealer_cards.set_cards(
            self.state.dealer_cards,
            hole_card=len(self.state.dealer_cards) == 1,
        )
        self.player_cards.set_cards(self.state.player_cards)
        self.dealer_total.setText(_hand_caption(self.state.dealer_cards, dealer=True))
        self.player_total.setText(_hand_caption(self.state.player_cards))
        self.dealer_hint.setVisible(not self.state.dealer_cards)
        self.player_hint.setVisible(not self.state.player_cards)

        self.analysis = self.state.analysis()
        self._update_recommendation()
        self._update_probabilities()

    def _rules_caption(self) -> str:
        rules = self.state.settings.rules
        parts = ["S17" if not rules.dealer_hits_soft_17 else "H17"]
        parts.append(f"BJ {rules.blackjack_payout:g}:1")
        if rules.double_after_split:
            parts.append("DAS")
        if rules.surrender_allowed:
            parts.append("LS")
        return " · ".join(parts)

    def _update_recommendation(self) -> None:
        analysis = self.analysis
        if analysis is None:
            self.action_label.setText("—")
            self.action_label.setStyleSheet("")
            self.ev_label.setText("—")
            self.rec_badge.setText("WAITING")
            self.rec_badge.setProperty("tone", "")
            self.rec_badge.style().unpolish(self.rec_badge)
            self.rec_badge.style().polish(self.rec_badge)
            self.summary_label.setText("Enter both hands to see the best available action.")
            self.rec_note.setText("")
            for key, value in self.metric_values.items():
                value.setText("—")
            for button in self.action_buttons.values():
                button.setEnabled(False)
                button.setText(button.property("action"))
                button.setToolTip("Add both hands first.")
                button.setChecked(False)
            return

        action = analysis.recommended
        selected = self.state.selected_action
        self.action_label.setText(action)
        color = theme.ACTION_COLORS.get(action, theme.TEXT)
        self.action_label.setStyleSheet(f"color: {color};")
        self.ev_label.setText(_ev(analysis.recommended_ev))
        self.rec_badge.setText("LOGGED" if selected else "BEST PLAY")
        tone = "good" if action in ("STAND", "DOUBLE") else ""
        self.rec_badge.setProperty("tone", tone)
        self.rec_badge.style().unpolish(self.rec_badge)
        self.rec_badge.style().polish(self.rec_badge)

        summary = analysis.summary
        self.metric_values["win"].setText(_pct(summary.p_win))
        self.metric_values["loss"].setText(_pct(summary.p_loss))
        self.metric_values["push"].setText(_pct(summary.p_push))
        self.metric_values["bust"].setText(_pct(summary.p_bust))
        self.summary_label.setText(analysis.explanation)
        if selected:
            self.rec_note.setText(
                f"Recorded decision: {selected}. The recommendation remains visible for comparison."
            )
        else:
            self.rec_note.setText(
                "Expected values are per one unit wagered. Suits do not affect these values."
            )

        for name, button in self.action_buttons.items():
            result = analysis.actions.get(name)
            available = bool(result and result.available)
            button.setEnabled(available)
            button.setText(f"{name}\n{_ev(result.ev) if result else '—'}")
            button.setChecked(selected == name)
            if result and result.reason:
                button.setToolTip(result.reason)
            elif not available:
                button.setToolTip("This action is disabled by the configured table rules.")
            else:
                button.setToolTip(f"Record {name} as the decision.")

    def _update_probabilities(self) -> None:
        analysis = self.analysis
        if analysis is None:
            for bar in self.bars.values():
                bar.set_value(0.0)
            self.prob_context.setText("—")
            self.reach_label.setText("Player final: -")
            self.dealer_dist_label.setText("Dealer: -")
            return
        summary = analysis.summary
        self.bars["win"].set_value(summary.p_win)
        self.bars["loss"].set_value(summary.p_loss)
        self.bars["push"].set_value(summary.p_push)
        self.bars["bust"].set_value(summary.p_bust)
        distribution = analysis.dealer_distribution
        self.bars["dealer_bust"].set_value(distribution.bust_probability)
        cards = len(self.state.dealer_cards)
        context = f"dealer {cards} card" + ("" if cards == 1 else "s")
        if analysis.dealer_natural_excluded:
            context += " · peek passed"
        self.prob_context.setText(context)
        self.reach_label.setText(
            "Player final: "
            + " · ".join(
                f"{total} {getattr(summary, f'p{total}') * 100:.0f}%"
                for total in (17, 18, 19, 20, 21)
            )
        )
        percent = distribution.as_percent()
        parts = []
        for key in ("17", "18", "19", "20", "21"):
            value = percent.get(key)
            if value is None or value <= 0.05:
                continue
            parts.append(f"{key} {value:.1f}%")
        blackjack = percent.get("Blackjack", 0.0)
        if blackjack > 0.05:
            parts.append(f"BJ {blackjack:.1f}%")
        self.dealer_dist_label.setText(
            "Dealer final: " + " · ".join(parts) if parts else "Dealer final: -"
        )


__all__ = ["TablePage", "RANK_BUTTONS", "ACTIONS"]
