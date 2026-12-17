"""State-machine tests for independent split hands and double locking."""

from __future__ import annotations

import pytest

from config.settings import AppSettings
from engine.rules import Rules
from ui.state import (
    DOUBLE_COMPLETE,
    DOUBLE_PENDING_CARD,
    GameState,
    HAND_COMPLETE,
    HAND_READY,
    HAND_WAITING,
)


def make_state(**rule_overrides) -> GameState:
    return GameState(AppSettings(bet=10.0, rules=Rules(**rule_overrides)))


def add_dealer_upcard(state: GameState, rank: str = "6") -> None:
    state.add_card_to("dealer", rank)


def test_double_locks_after_exactly_one_card_and_doubles_stake():
    state = make_state()
    state.add_card_to("player", "5")
    state.add_card_to("player", "6")
    add_dealer_upcard(state, "6")

    assert state.apply_action("DOUBLE")
    hand = state.active_hand
    assert state.tracked_play
    assert hand is not None
    assert hand.doubled
    assert hand.status == DOUBLE_PENDING_CARD
    assert hand.is_double_pending
    assert hand.stake == 20.0
    assert state.total_stake == 20.0
    assert hand.actions[-1] == "DOUBLE"
    assert state.analysis() is None
    assert not state.apply_action("HIT")
    assert not state.apply_action("STAND")
    assert not state.apply_action("DOUBLE")
    assert not state.apply_action("SPLIT")
    assert state.hand_settlement() is None

    card = state.add_card_to("player", "10")
    assert card is not None
    assert state.all_hands_complete
    assert [c.rank for c in hand.cards] == ["5", "6", "10"]
    assert hand.status == DOUBLE_COMPLETE
    assert hand.is_double_complete
    assert hand.stake == 20.0
    assert state.analysis() is None
    assert not state.apply_action("HIT")
    assert not state.apply_action("STAND")
    assert not state.apply_action("DOUBLE")
    assert not state.apply_action("SPLIT")

    # The single card limit is enforced by the state, not only by the UI.
    state.select_hand(0)
    assert state.add_card_to("player", "5") is None
    assert [c.rank for c in hand.cards] == ["5", "6", "10"]


def test_split_das_double_applies_to_one_hand_only():
    state = make_state()
    state.add_card_to("player", "8")
    state.add_card_to("player", "8")
    add_dealer_upcard(state, "6")
    assert state.apply_action("SPLIT")

    assert state.split_count == 1
    assert len(state.hands) == 2
    assert state.total_stake == 20.0
    assert all(hand.status == HAND_WAITING for hand in state.hands)
    assert all(hand.from_split for hand in state.hands)
    assert state.analysis() is None

    # Give the first hand 8 + A = 19, then double it.
    assert state.add_card_to("player", "A") is not None
    first = state.hands[0]
    assert first.status == HAND_READY
    assert first.total == 19
    assert state.apply_action("DOUBLE")
    assert first.doubled
    assert first.status == DOUBLE_PENDING_CARD
    assert first.stake == 20.0
    assert state.total_stake == 30.0
    assert state.hands[1].stake == 10.0

    # The double card completes and locks only the active hand.
    assert state.add_card_to("player", "10") is not None
    assert [c.rank for c in first.cards] == ["8", "A", "10"]
    assert first.status == DOUBLE_COMPLETE
    assert first.total == 19
    assert state.hands[1].status == HAND_WAITING
    assert state.active_hand is state.hands[1]

    # Going back to the doubled hand must not allow any more cards/actions.
    state.select_hand(0)
    assert state.add_card_to("player", "5") is None
    assert not state.apply_action("HIT")
    assert len(first.cards) == 3


def test_double_is_unavailable_when_rules_disable_it():
    state = make_state(double_allowed=False)
    state.add_card_to("player", "5")
    state.add_card_to("player", "6")
    add_dealer_upcard(state, "6")
    analysis = state.analysis()
    assert analysis is not None
    assert not analysis.actions["DOUBLE"].available
    assert not state.apply_action("DOUBLE")
    assert not state.tracked_play
    assert state.active_hand.stake == 10.0


def test_double_after_split_respects_das_rule():
    state = make_state(double_after_split=False)
    state.add_card_to("player", "8")
    state.add_card_to("player", "8")
    add_dealer_upcard(state, "6")
    assert state.apply_action("SPLIT")
    assert state.add_card_to("player", "3") is not None
    assert state.hands[0].total == 11
    assert not state.apply_action("DOUBLE")
    assert state.hands[0].stake == 10.0


def test_split_aces_receive_one_card_then_lock():
    state = make_state()
    state.add_card_to("player", "A")
    state.add_card_to("player", "A")
    add_dealer_upcard(state, "6")
    assert state.apply_action("SPLIT")

    assert len(state.hands) == 2
    assert all(hand.split_aces_locked for hand in state.hands)
    assert all(hand.status == HAND_WAITING for hand in state.hands)

    assert state.add_card_to("player", "9") is not None
    first = state.hands[0]
    assert first.status == HAND_COMPLETE
    assert first.total == 20
    assert state.active_hand is state.hands[1]

    assert state.add_card_to("player", "7") is not None
    assert state.all_hands_complete
    assert state.hands[1].status == HAND_COMPLETE

    state.select_hand(0)
    assert state.analysis() is None
    assert state.add_card_to("player", "2") is None
    assert not state.apply_action("HIT")


def test_resplit_creates_three_hands_and_respects_total_limit():
    state = make_state(max_splits=2)
    state.add_card_to("player", "8")
    state.add_card_to("player", "8")
    add_dealer_upcard(state, "6")
    assert state.apply_action("SPLIT")
    assert state.split_count == 1

    # First split hand gets the matching 8 and is re-split.
    assert state.add_card_to("player", "8") is not None
    first = state.hands[0]
    assert first.total == 16
    assert state.analysis().actions["SPLIT"].available
    assert state.apply_action("SPLIT")
    assert state.split_count == 2
    assert len(state.hands) == 3
    assert state.total_stake == 30.0
    assert all(hand.status == HAND_WAITING for hand in state.hands[:2])

    # No further split is legal after the round-wide limit is consumed.
    assert state.add_card_to("player", "8") is not None
    assert state.active_hand is not None
    assert state.active_hand.total == 16
    assert not state.analysis().actions["SPLIT"].available
    assert not state.apply_action("SPLIT")
    assert state.split_count == 2


def test_split_hands_have_independent_cards_and_recommendations():
    state = make_state()
    state.add_card_to("player", "8")
    state.add_card_to("player", "8")
    add_dealer_upcard(state, "6")
    assert state.apply_action("SPLIT")

    assert state.add_card_to("player", "3") is not None
    assert state.hands[0].total == 11
    assert state.hands[0].status == HAND_READY

    assert state.select_hand(1)
    assert state.add_card_to("player", "10") is not None
    assert state.hands[1].total == 18
    assert state.hands[1].status == HAND_READY
    assert state.analysis().player.total == 18

    assert state.select_hand(0)
    assert [c.rank for c in state.player_cards] == ["8", "3"]
    assert state.analysis().player.total == 11
    assert state.analysis().actions["SURRENDER"].available is False


def test_doubled_hand_settles_with_doubled_stake():
    state = make_state()
    state.add_card_to("player", "5")
    state.add_card_to("player", "6")
    add_dealer_upcard(state, "6")
    assert state.apply_action("DOUBLE")
    assert state.add_card_to("player", "10") is not None
    # Dealer 6-10-9 = 25, bust. Player 5-6-10 = 21 with a doubled stake.
    state.add_card_to("dealer", "10")
    state.add_card_to("dealer", "9")

    settlement = state.tracked_settlement()
    assert settlement is not None
    assert settlement["outcome"] == "win"
    assert settlement["bet"] == 20.0
    assert settlement["net"] == 20.0
    hand, outcome, net = settlement["hands"][0]
    assert hand.doubled
    assert outcome == "win"
    assert net == 20.0


def test_split_twenty_one_is_settled_as_ordinary_twenty_one():
    state = make_state()
    state.add_card_to("player", "A")
    state.add_card_to("player", "A")
    add_dealer_upcard(state, "6")
    assert state.apply_action("SPLIT")
    assert state.add_card_to("player", "10") is not None
    assert state.add_card_to("player", "10") is not None
    # Both hands are 21, but neither is a natural after splitting.
    state.add_card_to("dealer", "10")
    state.add_card_to("dealer", "8")

    settlement = state.tracked_settlement()
    assert settlement is not None
    assert settlement["outcome"] == "win"
    assert settlement["bet"] == 20.0
    assert settlement["net"] == 20.0


def test_untracked_actions_keep_selection_behavior():
    state = make_state()
    state.add_card_to("player", "10")
    state.add_card_to("player", "7")
    add_dealer_upcard(state, "9")
    assert state.apply_action("HIT")
    assert state.selected_action == "HIT"
    assert not state.tracked_play
    assert state.apply_action("STAND")
    assert state.selected_action == "STAND"
    assert state.active_hand.status == HAND_READY


def test_tracked_round_records_ordered_hand_snapshots():
    state = make_state()
    state.add_card_to("player", "8")
    state.add_card_to("player", "8")
    add_dealer_upcard(state, "6")
    assert state.apply_action("SPLIT")

    assert state.add_card_to("player", "9") is not None
    assert state.apply_action("STAND")
    assert state.add_card_to("player", "10") is not None
    assert state.apply_action("STAND")
    state.add_card_to("dealer", "10")
    state.add_card_to("dealer", "9")

    record = state.record_round("win", 1.0)
    assert record.action == "SPLIT"
    assert record.recommended == "SPLIT"
    assert record.bet == 20.0
    assert record.net == 20.0
    assert record.outcome == "win"
    assert len(record.hands) == 2
    assert [hand.total for hand in record.hands] == [17, 18]
    assert all(hand.from_split for hand in record.hands)
    assert all(hand.stake == 10.0 for hand in record.hands)
    assert all(hand.outcome == "win" for hand in record.hands)
    assert [hand.action for hand in record.hands] == ["STAND", "STAND"]
    assert record.player_total == 17
    assert state.hands == []
    assert state.dealer_cards == []


def test_tracked_round_cannot_be_recorded_before_settlement():
    state = make_state()
    state.add_card_to("player", "5")
    state.add_card_to("player", "6")
    add_dealer_upcard(state, "6")
    assert state.apply_action("DOUBLE")
    assert state.add_card_to("player", "10") is not None
    with pytest.raises(ValueError):
        state.record_round("win", 10.0)
