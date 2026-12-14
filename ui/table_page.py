"""Main table page: manual card entry, recommendation and probabilities."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from config.settings import AppSettings
from engine.cards import RANKS
from engine.hand import hand_value

from . import theme
from .dialogs import EndRoundDialog
from .mc_dialog import MonteCarloDialog
from .state import GameState
from .widgets import CardRow, Divider, ProbabilityBar

RANK_BUTTONS = ("2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A")
ACTIONS = ("HIT", "STAND", "DOUBLE", "SPLIT", "SURRENDER")


class TablePage(QWidget):
    settings_changed = Signal()

    def __init__(
        self,
        state: GameState,
        settings: AppSettings,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.state = state
        self.settings = settings
        self.analysis = None
        self._build()
        self.state.changed.connect(self.refresh)
        self.state.message.connect(lambda _m: None)
        self.refresh()

    # ------------------------------------------------------------------
    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)
        content = QWidget()
        scroll.setWidget(content)
        root = QVBoxLayout(content)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(14)
        root.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        page_title = QLabel("Live table")
        page_title.setObjectName("pageTitle")
        page_subtitle = QLabel(
            "Manual card entry \u2014 independent-draw RADMIR model, no card counting."
        )
        page_subtitle.setObjectName("pageSubtitle")
        titles.addWidget(page_title)
        titles.addWidget(page_subtitle)
        header.addLayout(titles)
        header.addStretch(1)
        self.round_badge = QLabel("ROUND 1")
        self.round_badge.setObjectName("badge")
        self.rules_badge = QLabel("")
        self.rules_badge.setObjectName("badge")
        header.addWidget(self.round_badge)
        header.addWidget(self.rules_badge)
        root.addLayout(header)

        body = QHBoxLayout()
        body.setSpacing(16)
        left = QVBoxLayout()
        left.setSpacing(12)
        right = QVBoxLayout()
        right.setSpacing(12)

        # dealer panel ---------------------------------------------------
        dealer_panel = QFrame()
        dealer_panel.setObjectName("panel")
        dealer_layout = QVBoxLayout(dealer_panel)
        dealer_layout.setContentsMargins(18, 14, 18, 14)
        dealer_layout.setSpacing(6)
        dealer_top = QHBoxLayout()
        dealer_label = QLabel("DEALER")
        dealer_label.setObjectName("sectionTitle")
        dealer_top.addWidget(dealer_label)
        self.dealer_badge = QLabel("")
        self.dealer_badge.setObjectName("badge")
        dealer_top.addWidget(self.dealer_badge)
        dealer_top.addStretch(1)
        self.dealer_total = QLabel("\u2014")
        self.dealer_total.setObjectName("cardTotal")
        dealer_top.addWidget(self.dealer_total)
        dealer_layout.addLayout(dealer_top)
        self.dealer_cards = CardRow()
        dealer_layout.addWidget(self.dealer_cards)
        self.dealer_dist_label = QLabel("Enter the dealer upcard to see the outcome distribution.")
        self.dealer_dist_label.setObjectName("smallHint")
        self.dealer_dist_label.setWordWrap(True)
        dealer_layout.addWidget(self.dealer_dist_label)
        left.addWidget(dealer_panel)

        # player panel ---------------------------------------------------
        player_panel = QFrame()
        player_panel.setObjectName("panel")
        player_layout = QVBoxLayout(player_panel)
        player_layout.setContentsMargins(18, 14, 18, 14)
        player_layout.setSpacing(6)
        player_top = QHBoxLayout()
        player_label = QLabel("PLAYER")
        player_label.setObjectName("sectionTitle")
        player_top.addWidget(player_label)
        self.player_badge = QLabel("")
        self.player_badge.setObjectName("badge")
        player_top.addWidget(self.player_badge)
        player_top.addStretch(1)
        self.player_total = QLabel("\u2014")
        self.player_total.setObjectName("cardTotal")
        player_top.addWidget(self.player_total)
        player_layout.addLayout(player_top)
        self.player_cards = CardRow()
        player_layout.addWidget(self.player_cards)
        self.player_hint = QLabel("Add at least one player card.")
        self.player_hint.setObjectName("smallHint")
        player_layout.addWidget(self.player_hint)
        left.addWidget(player_panel)

        # input panel ----------------------------------------------------
        input_panel = QFrame()
        input_panel.setObjectName("panel")
        input_layout = QVBoxLayout(input_panel)
        input_layout.setContentsMargins(18, 14, 18, 14)
        input_layout.setSpacing(10)

        target_row = QHBoxLayout()
        target_title = QLabel("ADD CARD TO")
        target_title.setObjectName("sectionTitle")
        target_row.addWidget(target_title)
        target_row.addSpacing(8)
        self.player_target = QPushButton("Player")
        self.player_target.setProperty("role", "target")
        self.player_target.setCheckable(True)
        self.player_target.setChecked(True)
        self.dealer_target = QPushButton("Dealer")
        self.dealer_target.setProperty("role", "target")
        self.dealer_target.setCheckable(True)
        target_group = QButtonGroup(self)
        target_group.setExclusive(True)
        target_group.addButton(self.player_target)
        target_group.addButton(self.dealer_target)
        self.player_target.clicked.connect(lambda: self._set_target("player"))
        self.dealer_target.clicked.connect(lambda: self._set_target("dealer"))
        target_row.addWidget(self.player_target)
        target_row.addWidget(self.dealer_target)
        target_row.addStretch(1)
        undo = QPushButton("Undo")
        undo.setProperty("role", "ghost")
        undo.clicked.connect(self.state.undo)
        clear = QPushButton("Clear")
        clear.setProperty("role", "ghost")
        clear.clicked.connect(self.state.clear_cards)
        target_row.addWidget(undo)
        target_row.addWidget(clear)
        input_layout.addLayout(target_row)
        self.target_hint = QLabel("Cards are added to the selected hand.")
        self.target_hint.setObjectName("smallHint")
        input_layout.addWidget(self.target_hint)

        rank_grid = QGridLayout()
        rank_grid.setHorizontalSpacing(6)
        rank_grid.setVerticalSpacing(6)
        for index, rank in enumerate(RANK_BUTTONS):
            button = QPushButton(rank)
            button.setProperty("role", "rank")
            if rank == "A":
                button.setProperty("ace", "true")
            button.setToolTip(f"Add {rank} to the selected hand")
            button.clicked.connect(lambda _checked=False, r=rank: self._add_card(r))
            rank_grid.addWidget(button, index // 7, index % 7)
        input_layout.addLayout(rank_grid)

        bottom_row = QHBoxLayout()
        bottom_row.addWidget(QLabel("Bet"))
        self.bet_spin = QDoubleSpinBox()
        self.bet_spin.setRange(0.01, 1_000_000.0)
        self.bet_spin.setDecimals(2)
        self.bet_spin.setPrefix("$ ")
        self.bet_spin.setValue(max(0.01, float(self.settings.bet)))
        self.bet_spin.setFixedWidth(120)
        self.bet_spin.valueChanged.connect(self._bet_changed)
        bottom_row.addWidget(self.bet_spin)
        bottom_row.addStretch(1)
        new_round = QPushButton("New round")
        new_round.clicked.connect(self.state.new_round)
        self.end_round = QPushButton("End round")
        self.end_round.setProperty("role", "primary")
        self.end_round.clicked.connect(self._end_round)
        bottom_row.addWidget(new_round)
        bottom_row.addWidget(self.end_round)
        input_layout.addLayout(bottom_row)
        left.addWidget(input_panel)
        left.addStretch(1)

        # recommendation panel ------------------------------------------
        rec_panel = QFrame()
        rec_panel.setObjectName("recommendationPanel")
        rec_layout = QVBoxLayout(rec_panel)
        rec_layout.setContentsMargins(18, 16, 18, 16)
        rec_layout.setSpacing(10)
        rec_header = QHBoxLayout()
        rec_title = QLabel("RECOMMENDATION")
        rec_title.setObjectName("sectionTitle")
        rec_header.addWidget(rec_title)
        rec_header.addStretch(1)
        self.rec_badge = QLabel("")
        self.rec_badge.setObjectName("badge")
        rec_header.addWidget(self.rec_badge)
        rec_layout.addLayout(rec_header)

        action_row = QHBoxLayout()
        self.action_label = QLabel("\u2014")
        self.action_label.setObjectName("hugeAction")
        action_row.addWidget(self.action_label)
        action_row.addStretch(1)
        rec_layout.addLayout(action_row)

        ev_row = QHBoxLayout()
        ev_caption = QLabel("EXPECTED VALUE")
        ev_caption.setObjectName("statTitle")
        ev_caption.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.ev_label = QLabel("")
        self.ev_label.setObjectName("evBig")
        self.ev_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        ev_row.addWidget(ev_caption)
        ev_row.addStretch(1)
        ev_row.addWidget(self.ev_label)
        rec_layout.addLayout(ev_row)

        self.explanation = QLabel("Enter cards to get a recommendation.")
        self.explanation.setObjectName("explanation")
        self.explanation.setWordWrap(True)
        rec_layout.addWidget(self.explanation)

        rec_layout.addWidget(Divider())
        ev_title = QLabel("ACTION EXPECTED VALUES (BETS)")
        ev_title.setObjectName("sectionTitle")
        rec_layout.addWidget(ev_title)
        self.ev_summary = QLabel("Enter cards to compare the available actions.")
        self.ev_summary.setObjectName("smallHint")
        self.ev_summary.setTextFormat(Qt.TextFormat.RichText)
        self.ev_summary.setWordWrap(True)
        rec_layout.addWidget(self.ev_summary)

        decision_title = QLabel("DECISION TAKEN (recorded with the round)")
        decision_title.setObjectName("sectionTitle")
        rec_layout.addWidget(decision_title)
        action_buttons = QHBoxLayout()
        action_buttons.setSpacing(5)
        self.action_group = QButtonGroup(self)
        self.action_group.setExclusive(True)
        self.action_buttons: dict[str, QPushButton] = {}
        for action in ACTIONS:
            button = QPushButton(action)
            button.setProperty("role", "action")
            button.setCheckable(True)
            button.clicked.connect(lambda _checked, a=action: self.state.select_action(a))
            self.action_group.addButton(button)
            self.action_buttons[action] = button
            action_buttons.addWidget(button)
        rec_layout.addLayout(action_buttons)

        simulate = QPushButton("Monte Carlo simulation\u2026")
        simulate.clicked.connect(self._simulate)
        rec_layout.addWidget(simulate)
        self.rec_note = QLabel(
            "Independent draws: previous cards never lower future probabilities."
        )
        self.rec_note.setObjectName("smallHint")
        self.rec_note.setWordWrap(True)
        rec_layout.addWidget(self.rec_note)
        right.addWidget(rec_panel)

        # probability panel ---------------------------------------------
        prob_panel = QFrame()
        prob_panel.setObjectName("panel")
        prob_layout = QVBoxLayout(prob_panel)
        prob_layout.setContentsMargins(18, 14, 18, 14)
        prob_layout.setSpacing(6)
        prob_header = QLabel("PROBABILITIES")
        prob_header.setObjectName("sectionTitle")
        prob_layout.addWidget(prob_header)
        self.prob_context = QLabel("For the recommended action")
        self.prob_context.setObjectName("smallHint")
        prob_layout.addWidget(self.prob_context)
        self.bars = {
            "Win": ProbabilityBar("Win", theme.GREEN),
            "Loss": ProbabilityBar("Loss", theme.RED),
            "Push": ProbabilityBar("Push", theme.GOLD),
            "Bust": ProbabilityBar("Bust", "#e0674a"),
            "17": ProbabilityBar("Reach 17", theme.ACCENT),
            "18": ProbabilityBar("Reach 18", theme.ACCENT),
            "19": ProbabilityBar("Reach 19", theme.ACCENT),
            "20": ProbabilityBar("Reach 20", theme.ACCENT),
            "21": ProbabilityBar("Reach 21", theme.ACCENT),
            "Dealer bust": ProbabilityBar("Dealer bust", theme.PURPLE),
        }
        for bar in self.bars.values():
            prob_layout.addWidget(bar)
        self.prob_note = QLabel("")
        self.prob_note.setObjectName("smallHint")
        self.prob_note.setWordWrap(True)
        prob_layout.addWidget(self.prob_note)
        right.addWidget(prob_panel)
        right.addStretch(1)

        left_widget = QWidget()
        left_widget.setLayout(left)
        left_widget.setMinimumWidth(460)
        right_widget = QWidget()
        right_widget.setLayout(right)
        right_widget.setMinimumWidth(340)
        body.addWidget(left_widget, 5)
        body.addWidget(right_widget, 4)
        root.addLayout(body, 1)

    # ------------------------------------------------------------------
    def _set_target(self, target: str) -> None:
        self.state.set_target(target)
        self.refresh()

    def _add_card(self, rank: str) -> None:
        self.state.add_card(rank)

    def _bet_changed(self, value: float) -> None:
        self.settings.bet = float(value)
        self.settings_changed.emit()

    def _end_round(self) -> None:
        if not self.state.player_cards:
            QMessageBox.information(self, "End round", "Add player cards before ending the round.")
            return
        dialog = EndRoundDialog(self.state, self)
        if dialog.exec() == dialog.DialogCode.Accepted and dialog.result:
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
        self.rules_badge.setText(settings.rules.describe())
        self.round_badge.setText(f"ROUND {self.state.round_number}")
        self.player_target.setChecked(self.state.target == "player")
        self.dealer_target.setChecked(self.state.target == "dealer")
        self.target_hint.setText(
            "Cards are added to the player hand."
            if self.state.target == "player"
            else "Cards are added to the dealer hand."
        )
        if abs(self.bet_spin.value() - settings.bet) > 1e-9:
            self.bet_spin.blockSignals(True)
            self.bet_spin.setValue(max(0.01, float(settings.bet)))
            self.bet_spin.blockSignals(False)

        self.dealer_cards.set_cards(
            self.state.dealer_cards,
            hole_card=len(self.state.dealer_cards) == 1,
            placeholders=0 if self.state.dealer_cards else 1,
        )
        self.player_cards.set_cards(
            self.state.player_cards,
            placeholders=0 if self.state.player_cards else 2,
        )
        self.end_round.setEnabled(bool(self.state.player_cards))

        dealer_hv = hand_value(self.state.dealer_cards) if self.state.dealer_cards else None
        player_hv = hand_value(self.state.player_cards) if self.state.player_cards else None

        if player_hv:
            if player_hv.is_bust:
                text, badge, name = f"{player_hv.total}", "BUST", "badgeBad"
            elif player_hv.is_blackjack:
                text, badge, name = "21", "BLACKJACK", "badgeWarn"
            elif player_hv.soft:
                text, badge, name = f"{player_hv.total}", "SOFT", "badge"
            else:
                text, badge, name = f"{player_hv.total}", "", "badge"
            self.player_total.setText(text)
            self.player_badge.setText(badge)
            self.player_badge.setObjectName(name)
            self.player_badge.style().unpolish(self.player_badge)
            self.player_badge.style().polish(self.player_badge)
            self.player_hint.setText(
                f"{len(self.state.player_cards)} card(s), "
                f"{'soft' if player_hv.soft else 'hard'} total {player_hv.total}."
            )
        else:
            self.player_total.setText("\u2014")
            self.player_badge.setText("")
            self.player_hint.setText("Add at least one player card.")

        if dealer_hv:
            if dealer_hv.is_blackjack and len(self.state.dealer_cards) == 2:
                self.dealer_total.setText("21")
                self.dealer_badge.setText("BLACKJACK")
                self.dealer_badge.setObjectName("badgeWarn")
            elif dealer_hv.is_bust:
                self.dealer_total.setText(str(dealer_hv.total))
                self.dealer_badge.setText("BUST")
                self.dealer_badge.setObjectName("badgeBad")
            else:
                self.dealer_total.setText(str(dealer_hv.total))
                self.dealer_badge.setText("SOFT" if dealer_hv.soft else "")
                self.dealer_badge.setObjectName("badge")
            self.dealer_badge.style().unpolish(self.dealer_badge)
            self.dealer_badge.style().polish(self.dealer_badge)
        else:
            self.dealer_total.setText("\u2014")
            self.dealer_badge.setText("")

        analysis = self.state.analysis()
        self.analysis = analysis
        self._update_recommendation(analysis)
        self._update_probabilities(analysis)
        self._update_ev_grid(analysis)

    def _set_badge(self, badge: QLabel, text: str, name: str = "badge") -> None:
        badge.setText(text)
        badge.setObjectName(name)
        badge.style().unpolish(badge)
        badge.style().polish(badge)

    def _update_recommendation(self, analysis) -> None:
        recommended = analysis.recommended if analysis else None
        if analysis is None:
            self.action_label.setText("\u2014")
            self.action_label.setStyleSheet(f"color: {theme.TEXT_DIM};")
            self.ev_label.setText("")
            self.rec_badge.setText("AWAITING CARDS")
            self._set_badge(self.rec_badge, "AWAITING CARDS", "badge")
            self.explanation.setText(
                "Enter the dealer upcard and at least one player card. "
                "The engine will compare every action allowed by the configured rules."
            )
            self.prob_context.setText("For the recommended action")
            self.dealer_dist_label.setText(
                "Enter the dealer upcard to see the outcome distribution."
            )
            self.rec_note.setText(
                "Independent draws: previous cards never lower future probabilities."
            )
        else:
            if recommended:
                color = theme.action_color(recommended)
                self.action_label.setText(recommended)
                self.action_label.setStyleSheet(f"color: {color};")
                self.ev_label.setText(f"{analysis.recommended_ev:+.3f} bets")
                self.ev_label.setStyleSheet(f"color: {color};")
                if recommended == (self.state.selected_action or recommended):
                    self._set_badge(self.rec_badge, "BEST PLAY", "badgeGood")
                else:
                    self._set_badge(self.rec_badge, "SELECTED", "badgeWarn")
            else:
                self.action_label.setText("ROUND OVER")
                self.action_label.setStyleSheet(f"color: {theme.TEXT_MUTED};")
                self.ev_label.setText("")
                self._set_badge(self.rec_badge, "NO ACTION", "badgeBad")
            self.explanation.setText(analysis.explanation)
            if analysis.dealer_distribution.known_cards:
                parts = []
                labels = analysis.dealer_distribution.as_percent()
                for key in ("17", "18", "19", "20", "21", "Bust", "Blackjack"):
                    value = labels.get(key, 0.0)
                    if value >= 0.05:
                        parts.append(f"{key} {value:.1f}%")
                prefix = (
                    "Dealer final (peek passed)"
                    if analysis.dealer_natural_excluded > 0.0
                    else "Dealer final"
                )
                self.dealer_dist_label.setText(prefix + ": " + " \u00b7 ".join(parts))
            if analysis.dealer_natural_excluded > 0.0:
                self.rec_note.setText(
                    f"Dealer peek: {analysis.dealer_natural_excluded * 100:.1f}% "
                    "natural-blackjack branch excluded. Independent draws: previous "
                    "cards never lower future probabilities."
                )
            else:
                self.rec_note.setText(
                    "Independent draws: previous cards never lower future probabilities."
                )

        self.action_buttons: dict[str, QPushButton]
        for action, button in self.action_buttons.items():
            available = bool(analysis and analysis.actions[action].available)
            button.setEnabled(available)
            button.setToolTip(
                (analysis.actions[action].reason if analysis else "Add cards first")
                if not available
                else f"EV {analysis.actions[action].ev:+.3f}"
            )
            button.blockSignals(True)
            button.setChecked(action == (self.state.effective_action() if analysis else None))
            button.blockSignals(False)

    def _update_ev_grid(self, analysis) -> None:
        if analysis is None:
            self.ev_summary.setText("Enter cards to compare the available actions.")
            return

        def part(action: str) -> str:
            evaluation = analysis.actions[action]
            if evaluation.available:
                return (
                    f'<span style="color:{theme.action_color(action)}; font-weight:800;">'
                    f"{action}</span> "
                    f'<span style="color:{theme.TEXT};">{evaluation.ev:+.3f}</span>'
                )
            return f'<span style="color:{theme.TEXT_DIM};">{action} \u2014</span>'

        first = "&nbsp;&nbsp;\u00b7&nbsp;&nbsp;".join(part(a) for a in ACTIONS[:3])
        second = "&nbsp;&nbsp;\u00b7&nbsp;&nbsp;".join(part(a) for a in ACTIONS[3:])
        self.ev_summary.setText(f"{first}<br>{second}")

    def _update_probabilities(self, analysis) -> None:
        summary = analysis.summary if analysis else None
        dealer_bust = (
            analysis.dealer_distribution.bust_probability if analysis else 0.0
        )
        self.bars["Dealer bust"].set_value(dealer_bust)
        if summary is None:
            for key in ("Win", "Loss", "Push", "Bust", "17", "18", "19", "20", "21"):
                self.bars[key].set_value(0.0)
            self.prob_context.setText("For the recommended action")
            self.prob_note.setText("")
            return
        self.bars["Win"].set_value(summary.p_win)
        self.bars["Loss"].set_value(summary.p_loss)
        self.bars["Push"].set_value(summary.p_push)
        self.bars["Bust"].set_value(summary.p_bust)
        self.bars["17"].set_value(summary.p17)
        self.bars["18"].set_value(summary.p18)
        self.bars["19"].set_value(summary.p19)
        self.bars["20"].set_value(summary.p20)
        self.bars["21"].set_value(summary.p21)
        recommended = analysis.recommended
        self.prob_context.setText(
            f"For {recommended} \u00b7 win/loss/push sum to 100%" if recommended
            else "Round is over"
        )
        notes = []
        if recommended == "SPLIT":
            notes.append("Totals and bust are per split hand; win/loss/push are round-level.")
        if recommended == "DOUBLE":
            notes.append("Double: probabilities reflect the single drawn card.")
        if recommended == "SURRENDER":
            notes.append("Surrender loses the configured fraction of the bet.")
        if analysis.player.is_blackjack:
            notes.append("Blackjack pays the configured payout unless the dealer also has blackjack.")
        self.prob_note.setText(" ".join(notes))


__all__ = ["TablePage"]
