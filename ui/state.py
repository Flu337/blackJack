"""Shared table state for the main window and compact overlay.

The table normally models one player hand.  After a confirmed SPLIT or DOUBLE
the state enters tracked hand-play mode, where each split hand has its own
cards, stake, status, recommendation and active-selection entry.  The legacy
single-hand methods and attributes remain available for the analysis-oriented
workflow and for existing callers/tests.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Callable

from PySide6.QtCore import QObject, Signal

from config.settings import AppSettings
from engine.analysis import Analysis, HandContext, analyze, dealer_hand_complete, settled_result
from engine.cards import Card, SUITS
from engine.hand import hand_value
from database.db import HandRecord, RoundRecord

HAND_READY = "ready"
HAND_WAITING = "waiting"
HAND_COMPLETE = "complete"
# Explicit Hustle Online DOUBLE states.  A confirmed double is neither a
# generic waiting hand nor a generic completed hand: it is waiting for exactly
# one card and then becomes permanently locked.
DOUBLE_PENDING_CARD = "DOUBLE_PENDING_CARD"
DOUBLE_COMPLETE = "DOUBLE_COMPLETE"
HAND_DOUBLE_PENDING_CARD = DOUBLE_PENDING_CARD
HAND_DOUBLE_COMPLETE = DOUBLE_COMPLETE


@dataclass
class PlayerHand:
    """One player hand in the shared round state."""

    hand_id: int
    cards: list[Card] = field(default_factory=list)
    base_bet: float = 0.0
    stake: float = 0.0
    doubled: bool = False
    from_split: bool = False
    split_value: int | None = None
    split_aces_locked: bool = False
    status: str = HAND_READY
    pending_action: str | None = None
    actions: list[str] = field(default_factory=list)
    last_analysis: Analysis | None = None

    @property
    def is_complete(self) -> bool:
        return self.status in (HAND_COMPLETE, DOUBLE_COMPLETE)

    @property
    def is_waiting(self) -> bool:
        return self.status in (HAND_WAITING, DOUBLE_PENDING_CARD)

    @property
    def is_ready(self) -> bool:
        return self.status == HAND_READY

    @property
    def is_double_pending(self) -> bool:
        return self.status == DOUBLE_PENDING_CARD

    @property
    def is_double_complete(self) -> bool:
        return self.status == DOUBLE_COMPLETE

    @property
    def total(self) -> int:
        return hand_value(self.cards).total if self.cards else 0

    @property
    def last_action(self) -> str | None:
        if self.actions:
            return self.actions[-1]
        return self.pending_action


class GameState(QObject):
    changed = Signal()
    message = Signal(str)
    round_completed = Signal(object)

    def __init__(self, settings: AppSettings, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.settings = settings
        self.hands: list[PlayerHand] = []
        self.active_hand_index = 0
        self.dealer_cards: list[Card] = []
        self.target = "player"
        self.undo_stack: list[str] = []
        self.round_number = 1
        self.selected_action: str | None = None
        self.tracked_play = False
        self.split_count = 0
        self.round_base_bet: float | None = None
        self.tracked_action: str | None = None
        self.tracked_analysis: Analysis | None = None
        self._analysis: Analysis | None = None
        self._analysis_valid = False
        self.generation = 0
        self._next_hand_id = 1

    # ------------------------------------------------------------------
    @property
    def active_hand(self) -> PlayerHand | None:
        if not self.hands:
            return None
        index = max(0, min(self.active_hand_index, len(self.hands) - 1))
        return self.hands[index]

    @property
    def player_cards(self) -> list[Card]:
        """Backward-compatible view of the active/only player hand."""
        hand = self.active_hand
        return hand.cards if hand is not None else []

    @player_cards.setter
    def player_cards(self, cards: list[Card]) -> None:
        cards = list(cards)
        self.hands.clear()
        self._reset_tracked_state()
        if cards:
            hand = self._new_hand(cards=cards)
            self.hands = [hand]
        self.active_hand_index = 0
        self.undo_stack.clear()
        self.invalidate()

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

    @property
    def all_hands_complete(self) -> bool:
        return bool(self.hands) and all(hand.is_complete for hand in self.hands)

    @property
    def total_stake(self) -> float:
        return sum(hand.stake for hand in self.hands)

    @property
    def can_receive_player_card(self) -> bool:
        if not self.tracked_play:
            return True
        hand = self.active_hand
        return bool(hand is not None and hand.is_waiting)

    # ------------------------------------------------------------------
    def _new_hand(self, *, cards: list[Card] | None = None, **kwargs) -> PlayerHand:
        base_bet = float(kwargs.pop("base_bet", self.settings.bet))
        stake = float(kwargs.pop("stake", base_bet))
        hand = PlayerHand(
            hand_id=self._next_hand_id,
            cards=list(cards or []),
            base_bet=base_bet,
            stake=stake,
            **kwargs,
        )
        self._next_hand_id += 1
        return hand

    def _ensure_single_hand(self) -> PlayerHand:
        if not self.hands:
            self.hands = [self._new_hand(base_bet=float(self.settings.bet))]
            self.active_hand_index = 0
        hand = self.active_hand
        assert hand is not None
        return hand

    def _reset_tracked_state(self) -> None:
        self.tracked_play = False
        self.split_count = 0
        self.round_base_bet = None
        self.tracked_action = None
        self.tracked_analysis = None
        self.selected_action = None

    def set_settings(self, settings: AppSettings) -> None:
        self.settings = settings
        self.invalidate()

    def invalidate(self) -> None:
        self._analysis_valid = False
        self._analysis = None

    # ------------------------------------------------------------------
    def hand_analysis(self, hand: PlayerHand | None = None) -> Analysis | None:
        hand = hand or self.active_hand
        if hand is None or not hand.cards or not self.dealer_cards:
            return None
        if self.tracked_play and not hand.is_ready:
            return None
        context = HandContext(
            from_split=hand.from_split,
            splits_used=self.split_count,
            split_aces_locked=hand.split_aces_locked,
        )
        try:
            return analyze(
                hand.cards,
                self.dealer_upcard_cards,
                self.settings.rules,
                self.settings.active(),
                context=context,
            )
        except ValueError:
            return None

    def analysis(self) -> Analysis | None:
        if self._analysis_valid:
            return self._analysis
        self._analysis_valid = True
        self._analysis = self.hand_analysis(self.active_hand)
        return self._analysis

    # ------------------------------------------------------------------
    def set_target(self, target: str) -> None:
        if target not in ("player", "dealer"):
            raise ValueError(target)
        self.target = target
        self.changed.emit()

    def add_card(self, rank: str, suit: str | None = None) -> Card | None:
        return self._add_to_target(self.target, rank, suit)

    def add_card_to(self, target: str, rank: str, suit: str | None = None) -> Card | None:
        """Add a card to an explicit hand (used by recognition)."""
        if target not in ("player", "dealer"):
            raise ValueError(target)
        return self._add_to_target(target, rank, suit)

    def _add_to_target(
        self, target: str, rank: str, suit: str | None
    ) -> Card | None:
        card = Card(rank, suit or random.choice(SUITS))
        if target == "dealer":
            self.dealer_cards.append(card)
            if not self.tracked_play:
                self.undo_stack.append("dealer")
            self.selected_action = None
            self.invalidate()
            self.changed.emit()
            return card

        hand = self.active_hand
        if self.tracked_play:
            if hand is None or not hand.is_waiting:
                return None
            hand.cards.append(card)
            self._finish_waiting_hand(hand)
            self.invalidate()
            self.changed.emit()
            return card

        hand = self._ensure_single_hand()
        hand.cards.append(card)
        self.undo_stack.append("player")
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
        if target == "player" and self.tracked_play:
            return None
        if target == "dealer":
            cards = self.dealer_cards
        else:
            hand = self.active_hand
            if hand is None:
                return None
            cards = hand.cards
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
        if target == "player" and self.tracked_play:
            return False
        if target == "dealer":
            cards = self.dealer_cards
        else:
            hand = self.active_hand
            if hand is None:
                return False
            cards = hand.cards
        if not 0 <= index < len(cards):
            return False
        cards.pop(index)
        self.selected_action = None
        self.invalidate()
        self.changed.emit()
        return True

    def undo(self) -> None:
        if self.tracked_play or not self.undo_stack:
            return
        target = self.undo_stack.pop()
        if target == "dealer":
            if self.dealer_cards:
                self.dealer_cards.pop()
        else:
            hand = self.active_hand
            if hand is not None and hand.cards:
                hand.cards.pop()
        self.selected_action = None
        self.invalidate()
        self.changed.emit()

    def clear_cards(self) -> None:
        self.hands.clear()
        self.active_hand_index = 0
        self.dealer_cards.clear()
        self.undo_stack.clear()
        self._reset_tracked_state()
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

    def select_hand(self, index: int) -> bool:
        if not 0 <= index < len(self.hands):
            return False
        if index == self.active_hand_index:
            return True
        self.active_hand_index = index
        self.selected_action = None
        self.generation += 1
        self.invalidate()
        self.changed.emit()
        return True

    # ------------------------------------------------------------------
    def _start_tracked_round(self, action: str, analysis: Analysis) -> None:
        self.tracked_play = True
        self.split_count = 0
        self.round_base_bet = float(self.settings.bet)
        self.tracked_action = action
        self.tracked_analysis = analysis
        self.undo_stack.clear()
        hand = self.active_hand
        if hand is not None:
            hand.base_bet = self.round_base_bet
            hand.stake = self.round_base_bet
        self.selected_action = action
        self.invalidate()

    def _advance_after_completion(self, completed_index: int) -> None:
        if not self.hands:
            self.invalidate()
            return
        next_index = None
        count = len(self.hands)
        for offset in range(1, count + 1):
            candidate = (completed_index + offset) % count
            if not self.hands[candidate].is_complete:
                next_index = candidate
                break
        if next_index is not None and next_index != self.active_hand_index:
            self.active_hand_index = next_index
            self.selected_action = None
            self.generation += 1
        self.invalidate()

    def _split_active(self) -> bool:
        hand = self.active_hand
        if hand is None or hand.is_complete or len(hand.cards) != 2:
            return False
        if hand.cards[0].value != hand.cards[1].value:
            return False
        value = hand.cards[0].value
        base = self.round_base_bet if self.round_base_bet is not None else float(self.settings.bet)
        self.split_count += 1
        locked = value == 1 and not self.settings.rules.hit_split_aces
        left = self._new_hand(
            cards=[hand.cards[0]],
            base_bet=base,
            stake=base,
            from_split=True,
            split_value=value,
            split_aces_locked=locked,
            status=HAND_WAITING,
            pending_action="DEAL",
        )
        right = self._new_hand(
            cards=[hand.cards[1]],
            base_bet=base,
            stake=base,
            from_split=True,
            split_value=value,
            split_aces_locked=locked,
            status=HAND_WAITING,
            pending_action="DEAL",
        )
        index = self.active_hand_index
        self.hands[index:index + 1] = [left, right]
        self.active_hand_index = index
        self.selected_action = "SPLIT"
        self.generation += 1
        self.invalidate()
        return True

    def _double_active(self, analysis: Analysis) -> bool:
        hand = self.active_hand
        if hand is None or hand.doubled or hand.is_complete:
            return False
        base = self.round_base_bet if self.round_base_bet is not None else float(self.settings.bet)
        hand.base_bet = base
        hand.stake = base * 2.0
        hand.doubled = True
        hand.actions.append("DOUBLE")
        hand.pending_action = "DOUBLE"
        hand.status = DOUBLE_PENDING_CARD
        hand.last_analysis = analysis
        self.selected_action = "DOUBLE"
        self.invalidate()
        return True

    def _finish_waiting_hand(self, hand: PlayerHand) -> None:
        hand_index = self.hands.index(hand)
        action = hand.pending_action
        hand.pending_action = None
        if action == "DOUBLE":
            hand.status = DOUBLE_COMPLETE
            self.selected_action = "DOUBLE"
            self._advance_after_completion(hand_index)
            return
        if action == "HIT":
            if hand_value(hand.cards).is_bust:
                hand.status = HAND_COMPLETE
                self.selected_action = None
                self._advance_after_completion(hand_index)
            else:
                hand.status = HAND_READY
                self.selected_action = None
            self.invalidate()
            return
        # A split-dealt second card.
        if hand.split_aces_locked:
            hand.actions.append("STAND")
            hand.status = HAND_COMPLETE
            self.selected_action = "STAND"
            self._advance_after_completion(hand_index)
        else:
            hand.status = HAND_READY
            self.selected_action = None
        self.invalidate()

    def apply_action(self, action: str) -> bool:
        """Apply a confirmed player action.

        HIT/STAND/SURRENDER on an untracked analysis hand keep the historical
        'select for the history record' behaviour.  A confirmed SPLIT or
        DOUBLE starts tracked hand-play mode; in tracked mode HIT, STAND,
        DOUBLE and SPLIT update the active hand's real state.
        """
        action = action.upper()
        if action not in ("HIT", "STAND", "DOUBLE", "SPLIT", "SURRENDER"):
            raise ValueError(action)
        analysis = self.analysis()
        if analysis is None or not analysis.actions.get(action) or not analysis.actions[action].available:
            return False

        if not self.tracked_play:
            if action in ("HIT", "STAND", "SURRENDER"):
                self.select_action(action)
                return True
            self._start_tracked_round(action, analysis)
            if action == "SPLIT":
                if not self._split_active():
                    self._reset_tracked_state()
                    return False
            else:  # DOUBLE
                if not self._double_active(analysis):
                    self._reset_tracked_state()
                    return False
            self.changed.emit()
            return True

        hand = self.active_hand
        if hand is None or hand.is_complete:
            return False

        if action == "HIT":
            hand.actions.append("HIT")
            hand.pending_action = "HIT"
            hand.status = HAND_WAITING
            hand.last_analysis = analysis
            self.selected_action = "HIT"
            self.invalidate()
        elif action == "STAND":
            hand.actions.append("STAND")
            hand.status = HAND_COMPLETE
            hand.pending_action = None
            hand.last_analysis = analysis
            self.selected_action = "STAND"
            self.invalidate()
            index = self.hands.index(hand)
            self._advance_after_completion(index)
        elif action == "DOUBLE":
            if not self._double_active(analysis):
                return False
        elif action == "SPLIT":
            if not self._split_active():
                return False
        else:
            return False
        self.changed.emit()
        return True

    # ------------------------------------------------------------------
    def hand_settlement(self) -> list[tuple[PlayerHand, str, float]] | None:
        """Per-hand deterministic settlement using the complete dealer hand."""
        if not self.hands or not dealer_hand_complete(
            self.dealer_cards, self.settings.rules
        ):
            return None
        results: list[tuple[PlayerHand, str, float]] = []
        for hand in self.hands:
            settled = settled_result(
                hand.cards,
                self.dealer_cards,
                self.settings.rules,
                hand.stake,
                from_split=hand.from_split,
            )
            if settled is None:
                return None
            results.append((hand, settled[0], settled[1]))
        return results

    def tracked_settlement(self) -> dict | None:
        """Aggregate settlement for a tracked round, when it is complete."""
        if not self.tracked_play or not self.all_hands_complete:
            return None
        hand_results = self.hand_settlement()
        if hand_results is None:
            return None
        net = sum(value for _hand, _outcome, value in hand_results)
        if abs(net) < 1e-9:
            outcome = "push"
        elif net > 0:
            outcome = "win"
        else:
            outcome = "loss"
        return {
            "hands": hand_results,
            "bet": self.total_stake,
            "net": net,
            "outcome": outcome,
        }

    def _hand_records(
        self, hand_results: list[tuple[PlayerHand, str, float]]
    ) -> list[HandRecord]:
        records: list[HandRecord] = []
        for hand, outcome, net in hand_results:
            value = hand_value(hand.cards)
            analysis = hand.last_analysis
            summary = analysis.summary if analysis else None
            records.append(
                HandRecord(
                    cards=list(hand.cards),
                    total=value.total,
                    soft=value.soft,
                    natural=value.is_blackjack and not hand.from_split,
                    stake=float(hand.stake),
                    doubled=hand.doubled,
                    from_split=hand.from_split,
                    actions=list(hand.actions),
                    action=hand.actions[-1] if hand.actions else "",
                    recommended=analysis.recommended if analysis else None,
                    outcome=outcome,
                    net=float(net),
                    ev=(
                        analysis.recommended_ev
                        if analysis and analysis.recommended
                        else None
                    ),
                    p_win=summary.p_win if summary else None,
                    p_loss=summary.p_loss if summary else None,
                    p_push=summary.p_push if summary else None,
                    p_bust=summary.p_bust if summary else None,
                )
            )
        return records

    def effective_action(self) -> str | None:
        if self.tracked_play:
            hand = self.active_hand
            if hand is not None and hand.actions:
                return hand.actions[-1]
            return self.selected_action
        if self.selected_action:
            return self.selected_action
        analysis = self.analysis()
        return analysis.recommended if analysis else None

    def auto_outcome(self) -> tuple[str, float] | None:
        hand = self.active_hand
        if hand is None or not hand.cards or not self.dealer_cards:
            return None
        return settled_result(
            hand.cards,
            self.dealer_cards,
            self.settings.rules,
            hand.stake,
            from_split=hand.from_split,
        )

    def record_round(
        self,
        outcome: str,
        bet: float,
        notes: str = "",
        net: float | None = None,
        source: str = "manual",
    ) -> RoundRecord:
        hand = self.active_hand
        if hand is None:
            raise ValueError("Player has no cards")

        hand_records: list[HandRecord] = []
        if self.tracked_play:
            settlement = self.tracked_settlement()
            if settlement is None:
                raise ValueError(
                    "All hands must be complete and the dealer's final hand entered "
                    "before recording a split/double round"
                )
            hand_results = settlement["hands"]
            hand_records = self._hand_records(hand_results)
            bet = float(settlement["bet"])
            net = float(settlement["net"])
            outcome = str(settlement["outcome"])
            primary = hand_results[0][0]
            analysis = self.tracked_analysis
            player = hand_value(primary.cards)
        else:
            analysis = self.analysis()
            player = hand_value(hand.cards)

        dealer = hand_value(self.dealer_cards) if self.dealer_cards else None
        recommended = analysis.recommended if analysis else None
        if self.tracked_play:
            action = self.tracked_action or ""
        else:
            action = self.selected_action or recommended or ""
        if not self.tracked_play and net is None:
            if outcome == "surrender":
                net = -bet * self.settings.rules.surrender_fraction
            elif outcome == "win":
                natural = player.is_blackjack and not hand.from_split
                net = bet * (self.settings.rules.blackjack_payout if natural else 1.0)
            elif outcome == "loss":
                net = -bet
            else:
                net = 0.0
        summary = analysis.summary if analysis else None
        record = RoundRecord(
            player_cards=list(
                hand.cards if not self.tracked_play else hand_records[0].cards
            ),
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
            hands=hand_records,
        )
        self.round_completed.emit(record)
        self.round_number += 1
        self.clear_cards()
        self.changed.emit()
        return record


__all__ = [
    "DOUBLE_COMPLETE",
    "DOUBLE_PENDING_CARD",
    "GameState",
    "HAND_COMPLETE",
    "HAND_DOUBLE_COMPLETE",
    "HAND_DOUBLE_PENDING_CARD",
    "HAND_READY",
    "HAND_WAITING",
    "PlayerHand",
]
