"""Shared table state for the main window and compact overlay."""

from __future__ import annotations

import random
from typing import Callable

from PySide6.QtCore import QObject, Signal

from config.settings import AppSettings
from engine.analysis import Analysis, analyze, dealer_hand_complete
from engine.cards import Card, SUITS
from engine.hand import hand_value
from database.db import RoundRecord


class GameState(QObject):
    changed = Signal()
    message = Signal(str)
    round_completed = Signal(object)

    def __init__(self, settings: AppSettings, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.settings = settings
        self.player_cards: list[Card] = []
        self.dealer_cards: list[Card] = []
        self.target = "player"
        self.undo_stack: list[str] = []
        self.round_number = 1
        self.selected_action: str | None = None
        self._analysis: Analysis | None = None
        self._analysis_valid = False
        self.generation = 0

    # ------------------------------------------------------------------
    def set_settings(self, settings: AppSettings) -> None:
        self.settings = settings
        self.invalidate()

    def invalidate(self) -> None:
        self._analysis_valid = False
        self._analysis = None

    @property
    def dealer_upcard(self) -> Card | None:
        """The only dealer card visible while the player is deciding."""
        return self.dealer_cards[0] if self.dealer_cards else None

    @property
    def dealer_upcard_cards(self) -> list[Card]:
        """Explicit upcard-only view for the decision engine.

        Dealer cards after the first one are the hole/final cards.  They belong
        to settlement and history, never to hit/stand/double/split EV.
        """
        return self.dealer_cards[:1]

    def analysis(self) -> Analysis | None:
        if self._analysis_valid:
            return self._analysis
        self._analysis_valid = True
        if not self.player_cards or not self.dealer_cards:
            self._analysis = None
            return None
        try:
            self._analysis = analyze(
                self.player_cards,
                self.dealer_upcard_cards,
                self.settings.rules,
                self.settings.active(),
            )
        except ValueError:
            self._analysis = None
        return self._analysis

    # ------------------------------------------------------------------
    def set_target(self, target: str) -> None:
        if target not in ("player", "dealer"):
            raise ValueError(target)
        self.target = target
        self.changed.emit()

    def add_card(self, rank: str, suit: str | None = None) -> Card:
        card = Card(rank, suit or random.choice(SUITS))
        if self.target == "dealer":
            self.dealer_cards.append(card)
        else:
            self.player_cards.append(card)
        self.undo_stack.append(self.target)
        self.selected_action = None
        self.invalidate()
        self.changed.emit()
        return card

    def add_card_to(self, target: str, rank: str, suit: str | None = None) -> Card:
        """Add a card to an explicit hand (used by recognition).

        The manual entry path keeps working through :meth:`add_card`.
        """
        if target not in ("player", "dealer"):
            raise ValueError(target)
        card = Card(rank, suit or random.choice(SUITS))
        cards = self.dealer_cards if target == "dealer" else self.player_cards
        cards.append(card)
        self.undo_stack.append(target)
        self.selected_action = None
        self.invalidate()
        self.changed.emit()
        return card

    def replace_card(
        self, target: str, index: int, rank: str, suit: str | None = None
    ) -> Card | None:
        """Correct an existing card without pushing a new undo entry."""
        if target not in ("player", "dealer"):
            raise ValueError(target)
        cards = self.dealer_cards if target == "dealer" else self.player_cards
        if not 0 <= index < len(cards):
            return None
        current = cards[index]
        card = Card(rank, suit if suit is not None else current.suit)
        cards[index] = card
        self.selected_action = None
        self.invalidate()
        self.changed.emit()
        return card

    def remove_card(self, target: str, index: int) -> bool:
        if target not in ("player", "dealer"):
            raise ValueError(target)
        cards = self.dealer_cards if target == "dealer" else self.player_cards
        if not 0 <= index < len(cards):
            return False
        cards.pop(index)
        self.selected_action = None
        self.invalidate()
        self.changed.emit()
        return True

    def undo(self) -> None:
        if not self.undo_stack:
            return
        target = self.undo_stack.pop()
        cards = self.dealer_cards if target == "dealer" else self.player_cards
        if cards:
            cards.pop()
        self.selected_action = None
        self.invalidate()
        self.changed.emit()

    def clear_cards(self) -> None:
        self.player_cards.clear()
        self.dealer_cards.clear()
        self.undo_stack.clear()
        self.selected_action = None
        self.generation += 1
        self.invalidate()
        self.changed.emit()

    def new_round(self) -> None:
        self.clear_cards()
        self.round_number += 1
        self.changed.emit()

    def reset_rounds(self) -> None:
        """Reset the session counter without touching saved round history."""
        self.clear_cards()
        self.round_number = 0
        self.changed.emit()

    def select_action(self, action: str) -> None:
        self.selected_action = action
        self.changed.emit()

    # ------------------------------------------------------------------
    def effective_action(self) -> str | None:
        if self.selected_action:
            return self.selected_action
        analysis = self.analysis()
        return analysis.recommended if analysis else None

    def auto_outcome(self) -> tuple[str, float] | None:
        from engine.analysis import settled_result

        if not self.player_cards or not self.dealer_cards:
            return None
        return settled_result(
            self.player_cards,
            self.dealer_cards,
            self.settings.rules,
            self.settings.bet,
        )

    def record_round(
        self,
        outcome: str,
        bet: float,
        notes: str = "",
        net: float | None = None,
        source: str = "manual",
    ) -> RoundRecord:
        analysis = self.analysis()
        player = hand_value(self.player_cards)
        dealer = hand_value(self.dealer_cards) if self.dealer_cards else None
        recommended = analysis.recommended if analysis else None
        action = self.selected_action or recommended or ""
        if net is None:
            if outcome == "surrender":
                net = -bet * self.settings.rules.surrender_fraction
            elif outcome == "win":
                natural = player.is_blackjack and len(self.player_cards) == 2
                net = bet * (self.settings.rules.blackjack_payout if natural else 1.0)
            elif outcome == "loss":
                net = -bet
            else:
                net = 0.0
        summary = analysis.summary if analysis else None
        record = RoundRecord(
            player_cards=list(self.player_cards),
            dealer_cards=list(self.dealer_cards),
            player_total=player.total,
            dealer_total=dealer.total if dealer else None,
            action=action,
            recommended=recommended,
            outcome=outcome,
            bet=float(bet),
            net=float(net),
            ev=analysis.recommended_ev if analysis and recommended else None,
            p_win=summary.p_win if summary else None,
            p_loss=summary.p_loss if summary else None,
            p_push=summary.p_push if summary else None,
            p_bust=summary.p_bust if summary else None,
            rules=self.settings.rules.to_dict(),
            profile_name=self.settings.active().name,
            source=source,
            notes=notes,
        )
        self.round_completed.emit(record)
        self.round_number += 1
        self.clear_cards()
        self.changed.emit()
        return record


__all__ = ["GameState"]
