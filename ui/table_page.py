"""Blackjack table page: felt surface, real cards, input, recommendation."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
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

from i18n import t

from . import theme
from .card_assets import RANKS, SUITS, suit_icon
from .dialogs import EndRoundDialog
from .formatting import (
    action_tooltip,
    dealer_context,
    hand_caption,
    localized_explanation,
    payout_ratio,
    rules_caption,
    rules_description,
)
from .localized import LocalizedMixin
from .mc_dialog import MonteCarloDialog
from .state import DOUBLE_COMPLETE, DOUBLE_PENDING_CARD, GameState
from .widgets import CardRow, Divider, ProbabilityBar, clear_layout

RANK_BUTTONS = ("2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A")
ACTIONS = ("HIT", "STAND", "DOUBLE", "SPLIT", "SURRENDER")
# A recommended DOUBLE is always the highest-EV action.  The extra "strong"
# label is purely a presentation hint for clearly separated opportunities.
STRONG_DOUBLE_GAP = 0.10


def _pct(value: float | None) -> str:
    return "—" if value is None else f"{value * 100:.1f}%"


def _ev(value: float | None) -> str:
    return "—" if value is None else f"{value:+.3f}"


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


class TablePage(LocalizedMixin, QWidget):
    settings_changed = Signal()

    def __init__(
        self,
        state: GameState,
        settings,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._init_localized()
        self.state = state
        self.settings = settings
        self.analysis = None
        self._suit = "spades"
        self._suit_buttons: dict[str, QPushButton] = {}
        self._rank_buttons: list[QPushButton] = []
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
        body.addLayout(left, 1)

        right = self._build_side_panel()
        right.setFixedWidth(348)
        body.addWidget(right)
        root.addLayout(body, 1)
        root.addWidget(self._build_entry())

    def _header(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(10)
        text = QVBoxLayout()
        text.setSpacing(1)
        self.title_label = self.localized_label("table.title", "pageTitle")
        self.subtitle_label = self.localized_label("table.subtitle", "pageSubtitle")
        self.subtitle_label.setWordWrap(True)
        text.addWidget(self.title_label)
        text.addWidget(self.subtitle_label)
        row.addLayout(text)
        row.addStretch(1)

        self.round_badge = QLabel("")
        self.round_badge.setObjectName("badge")
        self.rules_badge = QLabel("")
        self.rules_badge.setObjectName("badge")
        row.addWidget(self.round_badge)
        row.addWidget(self.rules_badge)
        return row

    def _build_table(self) -> QWidget:
        table = FeltTable()
        table.setMaximumHeight(500)
        layout = QVBoxLayout(table)
        layout.setContentsMargins(24, 15, 24, 17)
        layout.setSpacing(4)

        dealer_head = QHBoxLayout()
        dealer_label = self.localized_label("table.dealer", "tableRole")
        self.dealer_total = QLabel("—")
        self.dealer_total.setObjectName("cardTotal")
        dealer_head.addWidget(dealer_label)
        dealer_head.addStretch(1)
        dealer_head.addWidget(self.dealer_total)
        layout.addLayout(dealer_head)

        self.dealer_cards = CardRow(width=86, height=120)
        layout.addWidget(self.dealer_cards)
        self.dealer_hint = QLabel("")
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
        self.blackjack_mark = QLabel("")
        self.blackjack_mark.setObjectName("tableRule")
        self.blackjack_mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.soft17_rule = QLabel("")
        self.soft17_rule.setObjectName("tableSubRule")
        self.soft17_rule.setAlignment(Qt.AlignmentFlag.AlignCenter)
        centre.addWidget(self.blackjack_mark)
        centre.addWidget(self.soft17_rule)
        middle.addWidget(left_rule, 1)
        middle.addLayout(centre)
        middle.addWidget(right_rule, 1)
        layout.addLayout(middle)

        player_head = QHBoxLayout()
        player_label = self.localized_label("table.player", "tableRole")
        self.player_context = QLabel("")
        self.player_context.setObjectName("fieldHint")
        self.player_total = QLabel("—")
        self.player_total.setObjectName("cardTotal")
        player_head.addWidget(player_label)
        player_head.addSpacing(8)
        player_head.addWidget(self.player_context)
        player_head.addStretch(1)
        player_head.addWidget(self.player_total)
        layout.addLayout(player_head)

        self.player_hands_area = QScrollArea()
        self.player_hands_area.setWidgetResizable(True)
        self.player_hands_area.setFrameShape(QFrame.Shape.NoFrame)
        self.player_hands_area.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.player_hands_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.player_hands_area.setMinimumHeight(126)
        self.player_hands_area.setMaximumHeight(160)
        self.player_hands_container = QWidget()
        self.player_hands_layout = QHBoxLayout(self.player_hands_container)
        self.player_hands_layout.setContentsMargins(0, 0, 0, 0)
        self.player_hands_layout.setSpacing(8)
        self.player_hands_area.setWidget(self.player_hands_container)
        layout.addWidget(self.player_hands_area)

        self.player_cards: CardRow | None = None
        self.player_hint = self.localized_label("table.player_hint", "tableHint")
        self.player_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.player_hint)
        return table

    def _build_entry(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("entryPanel")
        panel.setMinimumHeight(184)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(14, 11, 14, 12)
        layout.setSpacing(7)

        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(self.localized_label("table.deal_to", "fieldLabel"))

        self.player_target = self.localized_button(
            "table.player_button", role="target", checkable=True
        )
        self.dealer_target = self.localized_button(
            "table.dealer_button", role="target", checkable=True
        )
        target_group = QButtonGroup(self)
        target_group.setExclusive(True)
        for button in (self.player_target, self.dealer_target):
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

        top.addWidget(self.localized_label("table.suit", "fieldLabel"))

        self.auto_suit = self.localized_checkbox("table.auto_suit")
        self.auto_suit.setChecked(True)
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
            button.clicked.connect(lambda _checked=False, s=suit: self._choose_suit(s))
            self.suit_group.addButton(button)
            self._suit_buttons[suit] = button
            top.addWidget(button)
        self._suit_buttons["spades"].setChecked(True)

        self._auto_suit_changed(True)
        top.addStretch(1)

        self.undo_button = self.localized_button("table.undo", role="ghost")
        self._bind_tip(self.undo_button, "table.undo_tip")
        self.undo_button.clicked.connect(self.state.undo)
        clear = self.localized_button("table.clear", role="ghost")
        clear.clicked.connect(self.state.clear_cards)
        top.addWidget(self.undo_button)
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
            button.clicked.connect(lambda _checked=False, r=rank: self._add_card(r))
            self._rank_buttons.append(button)
            rank_row.addWidget(button)
        layout.addLayout(rank_row)

        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        bottom.addWidget(self.localized_label("table.bet", "fieldLabel"))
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
        layout.addLayout(bottom)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        actions.addStretch(1)
        new_round = self.localized_button("table.new_round", role="ghost")
        new_round.clicked.connect(self.state.new_round)
        actions.addWidget(new_round)
        self.reset_rounds = self.localized_button("table.reset_rounds", role="ghost")
        self._bind_tip(self.reset_rounds, "table.reset_rounds_tip")
        self.reset_rounds.clicked.connect(self._reset_rounds)
        actions.addWidget(self.reset_rounds)
        self.end_round = self.localized_button("table.end_round", role="primary")
        self.end_round.clicked.connect(self._end_round)
        actions.addWidget(self.end_round)
        layout.addLayout(actions)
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
        rec_head.addWidget(self.localized_label("table.recommendation", "sectionTitle"))
        rec_head.addStretch(1)
        self.rec_badge = QLabel("")
        self.rec_badge.setObjectName("badge")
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
        ev_caption = self.localized_label("table.expected_value", "metricLabel")
        self.ev_label = QLabel("—")
        self.ev_label.setObjectName("evBig")
        ev_box.addWidget(ev_caption, 0, Qt.AlignmentFlag.AlignRight)
        ev_box.addWidget(self.ev_label, 0, Qt.AlignmentFlag.AlignRight)
        action_row.addLayout(ev_box)
        rec.addLayout(action_row)

        rec.addWidget(Divider())

        metrics = QGridLayout()
        metrics.setContentsMargins(0, 0, 0, 0)
        metrics.setHorizontalSpacing(10)
        metrics.setVerticalSpacing(5)
        for index, (key, caption_key) in enumerate(
            (
                ("win", "table.metric_win"),
                ("loss", "table.metric_loss"),
                ("push", "table.metric_push"),
                ("bust", "table.metric_bust"),
            )
        ):
            cell = QVBoxLayout()
            cell.setSpacing(0)
            value = QLabel("—")
            value.setObjectName("metricValue")
            caption = self.localized_label(caption_key, "metricLabel")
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

        self.double_panel = QFrame()
        self.double_panel.setObjectName("doublePanel")
        double_layout = QVBoxLayout(self.double_panel)
        double_layout.setContentsMargins(14, 10, 14, 11)
        double_layout.setSpacing(4)
        double_layout.addWidget(
            self.localized_label("table.double_section", "sectionTitle")
        )
        self.double_indicator = QLabel("")
        self.double_indicator.setObjectName("doubleIndicator")
        self.double_indicator.setWordWrap(True)
        double_layout.addWidget(self.double_indicator)
        self.double_strength = QLabel("")
        self.double_strength.setObjectName("doubleStrength")
        self.double_strength.setWordWrap(True)
        double_layout.addWidget(self.double_strength)
        self.double_explanation = QLabel("")
        self.double_explanation.setObjectName("smallHint")
        self.double_explanation.setWordWrap(True)
        double_layout.addWidget(self.double_explanation)
        self.double_stats = QLabel("")
        self.double_stats.setObjectName("smallHint")
        self.double_stats.setWordWrap(True)
        double_layout.addWidget(self.double_stats)
        self.double_stake = QLabel("")
        self.double_stake.setObjectName("smallHint")
        self.double_stake.setWordWrap(True)
        double_layout.addWidget(self.double_stake)
        self.confirm_double_button = QPushButton(t("table.confirm_double"))
        self.confirm_double_button.setProperty("role", "primary")
        self.confirm_double_button.clicked.connect(self._confirm_double_direct)
        double_layout.addWidget(self.confirm_double_button)
        layout.addWidget(self.double_panel)

        action_frame = QFrame()
        action_frame.setObjectName("panel")
        action_layout = QVBoxLayout(action_frame)
        action_layout.setContentsMargins(12, 10, 12, 11)
        action_layout.setSpacing(7)
        action_layout.addWidget(self.localized_label("table.actions_ev", "sectionTitle"))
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
        probability_title.addWidget(self.localized_label("table.probability", "sectionTitle"))
        probability_title.addStretch(1)
        self.prob_context = QLabel("—")
        self.prob_context.setObjectName("fieldHint")
        self.prob_context.setAlignment(Qt.AlignmentFlag.AlignRight)
        probability_title.addWidget(self.prob_context)
        probability_layout.addLayout(probability_title)

        self._bar_keys = {
            "win": "table.bar_win",
            "loss": "table.bar_loss",
            "push": "table.bar_push",
            "bust": "table.bar_bust",
            "dealer_bust": "table.bar_dealer_bust",
        }
        self.bars = {
            "win": ProbabilityBar(t("table.bar_win"), theme.GREEN),
            "loss": ProbabilityBar(t("table.bar_loss"), theme.RED),
            "push": ProbabilityBar(t("table.bar_push"), theme.TEXT_MUTED),
            "bust": ProbabilityBar(t("table.bar_bust"), theme.GOLD),
            "dealer_bust": ProbabilityBar(t("table.bar_dealer_bust"), theme.CYAN),
        }
        for bar in self.bars.values():
            probability_layout.addWidget(bar)
        self.reach_label = QLabel("")
        self.reach_label.setObjectName("smallHint")
        self.reach_label.setWordWrap(True)
        probability_layout.addWidget(self.reach_label)
        self.dealer_dist_label = QLabel("")
        self.dealer_dist_label.setObjectName("smallHint")
        self.dealer_dist_label.setWordWrap(True)
        probability_layout.addWidget(self.dealer_dist_label)
        self.split_approx_note = QLabel("")
        self.split_approx_note.setObjectName("smallHint")
        self.split_approx_note.setStyleSheet(f"color: {theme.GOLD};")
        self.split_approx_note.setWordWrap(True)
        self.split_approx_note.setVisible(False)
        probability_layout.addWidget(self.split_approx_note)
        layout.addWidget(probability_frame)

        bottom = QHBoxLayout()
        self.mc_button = self.localized_button("table.mc_button", role="ghost")
        self._bind_tip(self.mc_button, "table.mc_tip")
        self.mc_button.clicked.connect(self._simulate)
        self.prob_note = self.localized_label("table.suits_visual", "fieldHint")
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

    def _select_hand(self, index: int) -> None:
        self.state.select_hand(index)

    def _choose_suit(self, suit: str) -> None:
        self._suit = suit
        self._suit_buttons[suit].setChecked(True)
        if self.auto_suit.isChecked():
            self.auto_suit.setChecked(False)

    def _auto_suit_changed(self, enabled: bool) -> None:
        for button in self._suit_buttons.values():
            button.setEnabled(True)
        self.auto_suit.setToolTip(
            t("table.auto_suit_tip_on")
            if enabled
            else t("table.auto_suit_tip_off")
        )

    def _add_card(self, rank: str) -> None:
        if self.state.target == "player" and not self.state.can_receive_player_card:
            self.state.message.emit(t("table.player_entry_blocked"))
            return
        suit = None if self.auto_suit.isChecked() else self._suit
        card = self.state.add_card(rank, suit)
        if card is None:
            self.state.message.emit(t("table.player_entry_blocked"))

    def _bet_changed(self, value: float) -> None:
        self.settings.bet = float(value)
        self._update_double_panel()
        self.settings_changed.emit()

    def _select_action(self, action: str) -> None:
        state = self.state
        if not state.tracked_play and action not in ("SPLIT", "DOUBLE"):
            state.select_action(action)
            return
        analysis = state.analysis()
        if analysis is None:
            return
        if action == "SPLIT" and not self._confirm_split():
            return
        if action == "DOUBLE" and not self._confirm_double():
            return
        if not state.apply_action(action):
            state.message.emit(t("table.action_disabled"))

    def _double_base_bet(self) -> float:
        if self.state.tracked_play:
            if self.state.round_base_bet is not None:
                return float(self.state.round_base_bet)
            hand = self.state.active_hand
            if hand is not None and hand.base_bet > 0:
                return float(hand.base_bet)
        return float(self.settings.bet)

    def _confirm_double_direct(self) -> None:
        if self.state.apply_action("DOUBLE"):
            self.state.message.emit(t("table.double_confirmed"))

    def _confirm_double(self) -> bool:
        hand = self.state.active_hand
        if hand is None:
            return False
        base = self._double_base_bet()
        title = t("table.double_confirm_title")
        text = t(
            "table.double_confirm_text",
            cards=" ".join(card.rank for card in hand.cards),
            total=hand.total,
            stake=f"${base:.2f}",
            doubled_stake=f"${base * 2.0:.2f}",
        )
        answer = QMessageBox.question(
            self,
            title,
            text,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def _confirm_split(self) -> bool:
        hand = self.state.active_hand
        if hand is None:
            return False
        base = self._double_base_bet()
        title = t("table.split_confirm_title")
        text = t(
            "table.split_confirm_text",
            cards=" ".join(card.rank for card in hand.cards),
            stake=f"${base:.2f}",
        )
        answer = QMessageBox.question(
            self,
            title,
            text,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def _reset_rounds(self) -> None:
        answer = QMessageBox.question(
            self,
            t("table.reset_rounds_title"),
            t("table.reset_rounds_text"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.state.reset_rounds()
        self.state.message.emit(t("table.reset_rounds_done"))

    def _end_round(self) -> None:
        if not self.state.player_cards:
            QMessageBox.information(
                self,
                t("table.end_round_title"),
                t("table.add_player_first"),
            )
            return
        if self.state.tracked_play and not self.state.all_hands_complete:
            QMessageBox.information(
                self,
                t("table.end_round_title"),
                t("table.complete_hands_first"),
            )
            return
        dialog = EndRoundDialog(self.state, self)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.result:
            data = dialog.result
            if not self.state.tracked_play:
                self.bet_spin.blockSignals(True)
                self.bet_spin.setValue(max(0.01, data["bet"]))
                self.bet_spin.blockSignals(False)
                self.settings.bet = float(data["bet"])
                self.state.selected_action = (
                    data["action"] or self.state.selected_action
                )
            self.state.record_round(
                data["outcome"],
                data["bet"],
                notes=data["notes"],
                net=data["net"],
            )
            self.settings_changed.emit()

    def _simulate(self) -> None:
        if self.state.tracked_play:
            QMessageBox.information(
                self,
                t("table.mc_dialog_title"),
                t("table.mc_unavailable_split"),
            )
            return
        if self.analysis is None:
            QMessageBox.information(
                self,
                t("table.mc_dialog_title"),
                t("table.enter_cards_first"),
            )
            return
        dialog = MonteCarloDialog(self.analysis, self.state, self.settings, self)
        dialog.exec()
        if self.settings.mc_samples:
            self.settings_changed.emit()

    # ------------------------------------------------------------------
    def retranslate(self) -> None:
        self.retranslate_registered()
        for suit, button in self._suit_buttons.items():
            name = t(f"suit.{suit}")
            button.setToolTip(name)
            button.setAccessibleName(name)
        for rank, button in zip(RANK_BUTTONS, self._rank_buttons):
            button.setToolTip(t("table.rank_tip", rank=rank))
        for key, bar in self.bars.items():
            bar.label.setText(t(self._bar_keys[key]))
        self._auto_suit_changed(self.auto_suit.isChecked())
        self.refresh()

    def refresh(self) -> None:
        settings = self.state.settings
        self.settings = settings
        rules = settings.rules
        self.rules_badge.setText(self._rules_caption())
        self.rules_badge.setToolTip(rules_description(rules))
        self.round_badge.setText(t("table.round", n=self.state.round_number))
        self.blackjack_mark.setText(
            t("table.blackjack_pays", ratio=payout_ratio(rules.blackjack_payout))
        )
        self.soft17_rule.setText(
            t("table.dealer_rule_hit")
            if rules.dealer_hits_soft_17
            else t("table.dealer_rule_stand")
        )
        self.player_target.setChecked(self.state.target == "player")
        self.dealer_target.setChecked(self.state.target == "dealer")
        if abs(self.bet_spin.value() - settings.bet) > 1e-9:
            self.bet_spin.blockSignals(True)
            self.bet_spin.setValue(max(0.01, float(settings.bet)))
            self.bet_spin.blockSignals(False)
        self.bet_spin.setEnabled(not self.state.tracked_play)
        self.bet_spin.setToolTip(
            t("table.bet_locked_tip") if self.state.tracked_play else ""
        )
        self.mc_button.setEnabled(not self.state.tracked_play)
        self.mc_button.setToolTip(
            t("table.mc_unavailable_split")
            if self.state.tracked_play
            else t("table.mc_tip")
        )
        self.undo_button.setEnabled(not self.state.tracked_play)
        self.undo_button.setToolTip(
            t("table.undo_locked")
            if self.state.tracked_play
            else t("table.undo_tip")
        )

        self.dealer_cards.set_cards(
            self.state.dealer_cards,
            hole_card=len(self.state.dealer_cards) == 1,
        )
        self._update_target_hint()
        self._refresh_player_hands()
        self.dealer_total.setText(hand_caption(self.state.dealer_cards, dealer=True))
        active = self.state.active_hand
        self.player_total.setText(
            hand_caption(active.cards, from_split=active.from_split)
            if active is not None and active.cards
            else "—"
        )
        if not self.state.dealer_cards:
            self.dealer_hint.setText(t("table.dealer_upcard"))
            self.dealer_hint.setVisible(True)
        elif len(self.state.dealer_cards) == 1:
            self.dealer_hint.setText(t("table.dealer_upcard_visible"))
            self.dealer_hint.setVisible(True)
        else:
            self.dealer_hint.setText(t("table.dealer_final_visible"))
            self.dealer_hint.setVisible(True)
        self.player_hint.setVisible(not self.state.player_cards)

        self.analysis = self.state.analysis()
        self._update_recommendation()
        self._update_double_panel()
        self._update_probabilities()

    def _rules_caption(self) -> str:
        return rules_caption(self.state.settings.rules)

    def _hand_status(self, hand, index: int) -> tuple[str, str]:
        if hand.status == DOUBLE_PENDING_CARD:
            return t("table.hand_badge_double_pending"), "warn"
        if hand.status == DOUBLE_COMPLETE:
            return t("table.hand_badge_double_complete"), "good"
        if hand.is_complete:
            return t("table.hand_badge_complete"), "good"
        if hand.is_waiting:
            return t("table.hand_badge_waiting"), "warn"
        if index == self.state.active_hand_index:
            return t("table.hand_badge_active"), "good"
        return t("table.hand_badge_ready"), ""

    def _refresh_player_hands(self) -> None:
        clear_layout(self.player_hands_layout)
        hands = self.state.hands
        if not hands:
            row = CardRow(width=86, height=120)
            row.set_cards([], placeholders=2)
            self.player_hands_layout.addWidget(row)
            self.player_cards = row
            self.player_hint.setVisible(True)
            self.player_hands_area.setMinimumHeight(126)
            self.player_hands_area.setMaximumHeight(126)
            self.player_context.setText("")
            self.player_context.setVisible(False)
            return

        if len(hands) == 1 and not self.state.tracked_play:
            row = CardRow(width=86, height=120)
            row.set_cards(hands[0].cards)
            self.player_hands_layout.addWidget(row)
            self.player_cards = row
            self.player_hands_area.setMinimumHeight(126)
            self.player_hands_area.setMaximumHeight(126)
            self.player_context.setText("")
            self.player_context.setVisible(False)
            return

        self.player_context.setVisible(True)
        self.player_context.setText(
            t(
                "table.hand_context",
                n=max(0, self.state.active_hand_index) + 1,
                total=len(hands),
            )
        )
        self.player_cards = None
        active_row: CardRow | None = None
        for index, hand in enumerate(hands):
            active = index == self.state.active_hand_index
            panel = QFrame()
            panel.setObjectName("handPanel")
            panel.setProperty("active", active)
            panel.style().unpolish(panel)
            panel.style().polish(panel)
            panel_layout = QVBoxLayout(panel)
            panel_layout.setContentsMargins(8, 5, 8, 6)
            panel_layout.setSpacing(3)

            header = QHBoxLayout()
            header.setSpacing(6)
            total_text = (
                hand_caption(hand.cards, from_split=hand.from_split)
                if hand.cards
                else "—"
            )
            stake_text = f"${hand.stake:.2f}"
            if hand.doubled:
                stake_text += " " + t("table.hand_doubled_marker")
            select = QPushButton(
                t(
                    "table.hand_summary",
                    n=index + 1,
                    total=total_text,
                    stake=stake_text,
                )
            )
            select.setProperty("role", "handSelect")
            select.setCursor(Qt.CursorShape.PointingHandCursor)
            select.setToolTip(t("table.hand_select_tip", n=index + 1))
            select.clicked.connect(
                lambda _checked=False, i=index: self._select_hand(i)
            )
            header.addWidget(select, 1)
            badge_text, tone = self._hand_status(hand, index)
            badge = QLabel(badge_text)
            badge.setObjectName("handBadge")
            badge.setProperty("tone", tone)
            header.addWidget(badge)
            panel_layout.addLayout(header)

            row = CardRow(width=64, height=86)
            row.set_cards(
                hand.cards,
                placeholders=1 if hand.is_waiting else 0,
            )
            panel_layout.addWidget(row)
            self.player_hands_layout.addWidget(panel)
            if active:
                active_row = row
        self.player_hands_layout.addStretch(1)
        self.player_cards = active_row
        self.player_hands_area.setMinimumHeight(150)
        self.player_hands_area.setMaximumHeight(150)
        self.player_hint.setVisible(not self.state.player_cards)

    def _update_target_hint(self) -> None:
        if self.state.target == "dealer":
            self.target_hint.setText(t("table.target_dealer"))
            return
        if not self.state.tracked_play:
            self.target_hint.setText(t("table.target_player"))
            return
        hand = self.state.active_hand
        if hand is None:
            self.target_hint.setText(t("table.target_player"))
        elif hand.is_waiting:
            key = {
                "DOUBLE": "table.hand_waiting_double",
                "HIT": "table.hand_waiting_hit",
                "DEAL": "table.hand_waiting_split",
            }.get(hand.pending_action or "", "table.hand_waiting_hit")
            self.target_hint.setText(t(key))
        elif hand.is_complete:
            if self.state.all_hands_complete:
                self.target_hint.setText(t("table.round_complete"))
            else:
                self.target_hint.setText(t("table.hand_complete_hint"))
        else:
            self.target_hint.setText(
                t(
                    "table.choose_action_hint",
                    n=self.state.active_hand_index + 1,
                )
            )

    def _update_recommendation(self) -> None:
        analysis = self.analysis
        if analysis is None:
            self.action_label.setText("—")
            self.action_label.setStyleSheet("")
            self.ev_label.setText("—")
            self.rec_badge.setText(t("table.waiting"))
            badge_tone = ""
            summary_text = t("table.enter_both")
            if self.state.tracked_play:
                hand = self.state.active_hand
                if hand is not None and hand.is_waiting:
                    key = {
                        "DOUBLE": "table.hand_waiting_double",
                        "HIT": "table.hand_waiting_hit",
                        "DEAL": "table.hand_waiting_split",
                    }.get(hand.pending_action or "", "table.hand_waiting_hit")
                    summary_text = t(key)
                elif hand is not None and hand.is_complete:
                    self.rec_badge.setText(t("table.hand_badge_complete"))
                    badge_tone = "good"
                    summary_text = (
                        t("table.round_complete")
                        if self.state.all_hands_complete
                        else t("table.hand_complete_hint")
                    )
            self.rec_badge.setProperty("tone", badge_tone)
            self.rec_badge.style().unpolish(self.rec_badge)
            self.rec_badge.style().polish(self.rec_badge)
            self.summary_label.setText(summary_text)
            self.rec_note.setText("")
            for value in self.metric_values.values():
                value.setText("—")
            for button in self.action_buttons.values():
                button.setEnabled(False)
                button.setText(button.property("action"))
                button.setToolTip(
                    t("table.action_disabled")
                    if self.state.tracked_play
                    else t("table.add_both_first")
                )
                button.setChecked(False)
            return

        action = analysis.recommended
        selected = self.state.selected_action
        legacy_selected = selected if not self.state.tracked_play else None
        if action is None:
            self.action_label.setText("—")
            self.action_label.setStyleSheet("")
            self.ev_label.setText("—")
            self.rec_badge.setText(t("table.waiting"))
            self.rec_badge.setProperty("tone", "")
            self.rec_badge.style().unpolish(self.rec_badge)
            self.rec_badge.style().polish(self.rec_badge)
            self.summary_label.setText(localized_explanation(analysis))
            self.rec_note.setText("")
            for value in self.metric_values.values():
                value.setText("—")
            for name, button in self.action_buttons.items():
                result = analysis.actions.get(name)
                available = bool(result and result.available)
                button.setEnabled(available)
                button.setText(f"{name}\n{_ev(result.ev) if result else '—'}")
                button.setToolTip(action_tooltip(analysis, name))
                button.setChecked(False)
            return

        self.action_label.setText(action)
        color = theme.ACTION_COLORS.get(action, theme.TEXT)
        self.action_label.setStyleSheet(f"color: {color};")
        self.ev_label.setText(_ev(analysis.recommended_ev))
        self.rec_badge.setText(
            t("table.logged") if legacy_selected else t("table.best_play")
        )
        tone = "good" if action in ("STAND", "DOUBLE") else ""
        self.rec_badge.setProperty("tone", tone)
        self.rec_badge.style().unpolish(self.rec_badge)
        self.rec_badge.style().polish(self.rec_badge)

        summary = analysis.summary
        approximate = "≈ " if analysis.summary_approximate else ""
        self.metric_values["win"].setText(approximate + _pct(summary.p_win))
        self.metric_values["loss"].setText(approximate + _pct(summary.p_loss))
        self.metric_values["push"].setText(approximate + _pct(summary.p_push))
        self.metric_values["bust"].setText(approximate + _pct(summary.p_bust))
        self.summary_label.setText(localized_explanation(analysis))
        if legacy_selected:
            self.rec_note.setText(
                t("table.recorded_decision", action=legacy_selected)
            )
        else:
            self.rec_note.setText(t("table.ev_per_unit"))

        for name, button in self.action_buttons.items():
            result = analysis.actions.get(name)
            available = bool(result and result.available)
            button.setEnabled(available)
            button.setText(f"{name}\n{_ev(result.ev) if result else '—'}")
            button.setChecked(legacy_selected == name)
            button.setToolTip(action_tooltip(analysis, name))

    def _set_double_indicator(self, text: str, tone: str) -> None:
        self.double_indicator.setText(text)
        color = {
            "good": theme.GREEN,
            "warn": theme.GOLD,
            "bad": theme.RED,
            "muted": theme.TEXT_MUTED,
        }.get(tone, theme.TEXT)
        self.double_indicator.setStyleSheet(
            f"color: {color}; font-weight: 800;"
        )
        self.double_panel.setProperty("tone", tone)
        self.double_panel.style().unpolish(self.double_panel)
        self.double_panel.style().polish(self.double_panel)

    def _set_double_button_role(self, primary: bool) -> None:
        self.confirm_double_button.setProperty(
            "role", "primary" if primary else "action"
        )
        self.confirm_double_button.style().unpolish(self.confirm_double_button)
        self.confirm_double_button.style().polish(self.confirm_double_button)

    def _update_double_panel(self) -> None:
        analysis = self.analysis
        hand = self.state.active_hand
        if analysis is None:
            if hand is not None and hand.is_double_pending:
                self.double_panel.setVisible(True)
                self._set_double_indicator(t("table.double_pending"), "warn")
                self.double_strength.setVisible(False)
                self.double_explanation.setText(t("table.hand_waiting_double"))
                self.double_explanation.setVisible(True)
                self.double_stats.setVisible(False)
                self.double_stake.setText(
                    t("table.double_stake_only", stake=f"${hand.stake:.2f}")
                )
                self.double_stake.setVisible(True)
                self.double_stake.setToolTip("")
                self.confirm_double_button.setText(t("table.confirm_double"))
                self.confirm_double_button.setEnabled(False)
                self._set_double_button_role(False)
                return
            if hand is not None and hand.is_double_complete:
                self.double_panel.setVisible(True)
                self._set_double_indicator(t("table.double_complete"), "good")
                self.double_strength.setVisible(False)
                self.double_explanation.setText(
                    t("table.double_complete_explanation")
                )
                self.double_explanation.setVisible(True)
                self.double_stats.setVisible(False)
                self.double_stake.setText(
                    t("table.double_stake_only", stake=f"${hand.stake:.2f}")
                )
                self.double_stake.setVisible(True)
                self.double_stake.setToolTip("")
                self.confirm_double_button.setText(t("table.confirm_double"))
                self.confirm_double_button.setEnabled(False)
                self._set_double_button_role(False)
                return
            self.double_panel.setVisible(False)
            return

        self.double_panel.setVisible(True)
        double_eval = analysis.actions.get("DOUBLE")
        self.confirm_double_button.setText(t("table.confirm_double"))
        if double_eval is None or not double_eval.available:
            self._set_double_indicator(t("table.double_unavailable"), "muted")
            self.double_strength.setVisible(False)
            self.double_explanation.setText(action_tooltip(analysis, "DOUBLE"))
            self.double_explanation.setVisible(True)
            self.double_stats.setVisible(False)
            self.double_stake.setVisible(False)
            self.confirm_double_button.setEnabled(False)
            self._set_double_button_role(False)
            return

        other_actions = [
            (name, action.ev)
            for name, action in analysis.actions.items()
            if name != "DOUBLE" and action.available
        ]
        best_other_name, best_other_ev = (
            max(other_actions, key=lambda item: item[1])
            if other_actions
            else ("", 0.0)
        )
        is_recommended = analysis.recommended == "DOUBLE"
        if is_recommended:
            self._set_double_indicator(t("table.double_recommended"), "good")
            gap = double_eval.ev - best_other_ev
            self.double_strength.setText(t("table.double_strong"))
            self.double_strength.setVisible(gap >= STRONG_DOUBLE_GAP)
            self.double_explanation.setText(
                t(
                    "table.double_explanation_recommended",
                    upcard=analysis.dealer_distribution.total,
                    action=best_other_name,
                    gap=gap,
                )
            )
        else:
            self._set_double_indicator(
                t("table.double_available_not_optimal"), "warn"
            )
            self.double_strength.setVisible(False)
            self.double_explanation.setText(
                t(
                    "table.double_explanation_not_optimal",
                    action=analysis.recommended or "—",
                    upcard=analysis.dealer_distribution.total,
                    double_ev=double_eval.ev,
                    action_ev=best_other_ev,
                )
            )
        self.double_explanation.setVisible(True)

        summary = double_eval.summary
        if summary is not None:
            self.double_stats.setText(
                t(
                    "table.double_stats",
                    win=f"{summary.p_win * 100:.1f}",
                    loss=f"{summary.p_loss * 100:.1f}",
                    push=f"{summary.p_push * 100:.1f}",
                    bust=f"{summary.p_bust * 100:.1f}",
                )
            )
            self.double_stats.setVisible(True)
        else:
            self.double_stats.setVisible(False)
        base = self._double_base_bet()
        doubled_stake = base * 2.0
        expected_amount = double_eval.ev * base
        sign = "+" if expected_amount >= 0 else "-"
        amount_text = f"{sign}${abs(expected_amount):.2f}"
        self.double_stake.setText(
            t(
                "table.double_stake_expected",
                stake=f"${doubled_stake:.2f}",
                amount=amount_text,
            )
        )
        self.double_stake.setToolTip(t("table.double_ev_note"))
        self.double_stake.setVisible(True)
        self.confirm_double_button.setEnabled(True)
        self._set_double_button_role(is_recommended)

    def _update_probabilities(self) -> None:
        analysis = self.analysis
        if analysis is None:
            for bar in self.bars.values():
                bar.set_value(0.0)
            self.prob_context.setText("—")
            self.reach_label.setText(t("table.player_final_unknown"))
            self.dealer_dist_label.setText(t("table.dealer_final_unknown"))
            self.split_approx_note.setText("")
            self.split_approx_note.setVisible(False)
            return
        summary = analysis.summary
        approximate = analysis.summary_approximate
        self.bars["win"].set_value(summary.p_win, approximate=approximate)
        self.bars["loss"].set_value(summary.p_loss, approximate=approximate)
        self.bars["push"].set_value(summary.p_push, approximate=approximate)
        self.bars["bust"].set_value(summary.p_bust, approximate=approximate)
        distribution = analysis.dealer_distribution
        self.bars["dealer_bust"].set_value(distribution.bust_probability)
        self.prob_context.setText(
            dealer_context(
                len(self.state.dealer_cards),
                peek_passed=analysis.dealer_natural_excluded > 0.0,
            )
        )
        self.reach_label.setText(
            t(
                "table.player_final",
                values=" · ".join(
                    f"{total} {getattr(summary, f'p{total}') * 100:.0f}%"
                    for total in (17, 18, 19, 20, 21)
                ),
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
            t("table.dealer_final", values=" · ".join(parts))
            if parts
            else t("table.dealer_final_unknown")
        )
        approximate = bool(analysis.summary_approximate)
        self.split_approx_note.setText(
            t("table.split_probability_approx") if approximate else ""
        )
        self.split_approx_note.setVisible(approximate)


__all__ = ["TablePage", "RANK_BUTTONS", "ACTIONS"]
