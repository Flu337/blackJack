"""Independent Stage 3 validation of the blackjack mathematics.

These tests deliberately use hand-computed expectations and direct
distribution checks rather than relying only on the UI.  They cover the
visible-information boundary: recommendations receive only the dealer upcard.
"""

from __future__ import annotations

import math

import pytest

from config.settings import AppSettings
from engine.analysis import analyze, dealer_hand_complete, settled_result
from engine.cards import Card
from engine.dealer import DealerDistribution, dealer_distribution
from engine.ev import EvCalculator
from engine.hand import hand_value
from engine.profile import ProbabilityProfile
from engine.rules import Rules
from ui.state import GameState

UNIFORM = ProbabilityProfile()
RULES = Rules()
CARDS = [Card(rank) for rank in ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")]


def cards(*ranks: str) -> list[Card]:
    return [Card(rank) for rank in ranks]


def calc(dealer_key, rules: Rules = RULES) -> EvCalculator:
    return EvCalculator(
        rules,
        UNIFORM,
        DealerDistribution({dealer_key: 1.0}),
    )


# ---------------------------------------------------------------------------
# Hand values and ace handling
# ---------------------------------------------------------------------------
def test_soft_hard_and_multiple_aces() -> None:
    assert hand_value(cards("A", "6")).total == 17
    assert hand_value(cards("A", "6")).soft
    assert hand_value(cards("A", "6", "10")).total == 17
    assert not hand_value(cards("A", "6", "10")).soft
    assert hand_value(cards("A", "A")).total == 12
    assert hand_value(cards("A", "A")).soft
    assert hand_value(cards("A", "A", "9")).total == 21
    assert hand_value(cards("A", "A", "9")).soft
    assert hand_value(cards("A", "A", "10")).total == 12
    assert not hand_value(cards("A", "A", "10")).soft
    assert hand_value(cards("A", "A", "10", "9")).total == 21


def test_natural_and_bust_are_distinct_from_twenty_one() -> None:
    natural = hand_value(cards("A", "K"))
    assert natural.is_blackjack and natural.total == 21
    assert not hand_value(cards("A", "5", "5")).is_blackjack
    assert hand_value(cards("A", "5", "5")).total == 21
    assert hand_value(cards("10", "6", "9")).is_bust
    assert not hand_value(cards("10", "6")).is_bust


# ---------------------------------------------------------------------------
# Exact dealer distribution and soft-17 rules
# ---------------------------------------------------------------------------
def test_dealer_six_upcard_distribution_matches_published_values() -> None:
    dist = dealer_distribution(cards("6"), UNIFORM, RULES)
    expected = {
        17: 0.165438,
        18: 0.106267,
        19: 0.106267,
        20: 0.101715,
        21: 0.097163,
        "bust": 0.423150,
    }
    for key, value in expected.items():
        assert dist.probability(key) == pytest.approx(value, abs=5e-6)
    assert sum(dist.probs.values()) == pytest.approx(1.0, abs=1e-12)


def test_dealer_ten_upcard_distribution_and_natural() -> None:
    dist = dealer_distribution(cards("10"), UNIFORM, RULES)
    assert dist.probability("blackjack") == pytest.approx(1 / 13, abs=1e-12)
    assert dist.probability(20) == pytest.approx(0.342194, abs=5e-6)
    assert dist.probability("bust") == pytest.approx(0.212109, abs=5e-6)
    assert sum(dist.probs.values()) == pytest.approx(1.0, abs=1e-12)


def test_dealer_ace_upcard_distribution_and_natural() -> None:
    dist = dealer_distribution(cards("A"), UNIFORM, RULES)
    assert dist.probability("blackjack") == pytest.approx(4 / 13, abs=1e-12)
    assert dist.probability("bust") == pytest.approx(0.115286, abs=5e-6)
    assert sum(dist.probs.values()) == pytest.approx(1.0, abs=1e-12)


def test_soft_seventeen_stands_or_hits_by_rule() -> None:
    s17 = dealer_distribution(cards("A", "6"), UNIFORM, RULES)
    assert s17.probs == {17: 1.0}
    assert dealer_hand_complete(cards("A", "6"), RULES)
    assert settled_result(cards("10", "7"), cards("A", "6"), RULES) == ("push", 0.0)

    h17_rules = Rules(dealer_hits_soft_17=True)
    h17 = dealer_distribution(cards("A", "6"), UNIFORM, h17_rules)
    assert h17.probability(17) < 1.0
    assert h17.probability("bust") > 0.0
    assert sum(h17.probs.values()) == pytest.approx(1.0, abs=1e-12)
    assert not dealer_hand_complete(cards("A", "6"), h17_rules)


def test_hard_seventeen_always_stands() -> None:
    dist = dealer_distribution(cards("10", "7"), UNIFORM, RULES)
    assert dist.probs == {17: 1.0}


def test_custom_profile_is_used_consistently() -> None:
    tens = ProbabilityProfile(weights={rank: (1.0 if rank == "10" else 0.0) for rank in
                                       ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")})
    dist = dealer_distribution(cards("10"), tens, RULES)
    assert dist.probs == {20: 1.0}

    twos = ProbabilityProfile(weights={rank: (1.0 if rank == "8" else 0.0) for rank in
                                       ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")})
    assert dealer_distribution(cards("8"), twos, RULES).probs == {"bust": 1.0}


# ---------------------------------------------------------------------------
# Settlement and expected value
# ---------------------------------------------------------------------------
def test_stand_ev_against_deterministic_dealer_hands() -> None:
    assert calc(17).ev_stand(18) == pytest.approx(1.0)
    assert calc(17).ev_stand(17) == pytest.approx(0.0)
    assert calc(17).ev_stand(16) == pytest.approx(-1.0)
    assert calc(17).ev_stand(21, natural=True) == pytest.approx(1.5)
    assert calc(17).ev_stand(21, natural=False) == pytest.approx(1.0)
    assert calc("bust").ev_stand(18) == pytest.approx(1.0)
    assert calc("blackjack").ev_stand(21, natural=True) == pytest.approx(0.0)
    assert calc("blackjack").ev_stand(20) == pytest.approx(-1.0)


def test_double_ev_is_independently_computed() -> None:
    rules = Rules()
    dist = dealer_distribution(cards("6"), UNIFORM, rules)
    evaluator = EvCalculator(rules, UNIFORM, dist)
    values = UNIFORM.value_distribution()
    expected = 0.0
    for value in range(1, 11):
        total = 11 + value
        expected += float(values[value]) * (-1.0 if total > 21 else evaluator.ev_stand(total))
    assert evaluator.ev_double(11, False) == pytest.approx(2.0 * expected, abs=1e-12)


def test_surrender_is_exactly_half_the_bet() -> None:
    a = analyze(cards("10", "6"), cards("10"), RULES, UNIFORM)
    assert a.recommended == "SURRENDER"
    assert a.actions["SURRENDER"].ev == pytest.approx(-0.5)
    assert a.summary.p_loss == 1.0
    assert a.summary.p_win == 0.0
    assert a.summary.p_push == 0.0


# ---------------------------------------------------------------------------
# Recommendations and probability invariants
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("player", "upcard", "expected"),
    [
        (("10", "Q"), "6", "STAND"),
        (("5", "6"), "6", "DOUBLE"),
        (("10", "6"), "10", "SURRENDER"),
        (("8", "8"), "10", "SPLIT"),
        (("A", "7"), "9", "HIT"),
        (("A", "8"), "6", "STAND"),
        (("A", "K"), "9", "STAND"),
    ],
)
def test_reference_recommendations(player, upcard, expected) -> None:
    a = analyze(cards(*player), cards(upcard), RULES, UNIFORM)
    assert a.recommended == expected
    available = [action for action in a.actions.values() if action.available]
    assert a.actions[expected].ev == max(action.ev for action in available)
    summary = a.summary
    total = summary.p_win + summary.p_loss + summary.p_push
    assert total == pytest.approx(1.0, abs=1e-10)
    assert all(0.0 <= value <= 1.0 for value in
               (summary.p_win, summary.p_loss, summary.p_push, summary.p_bust))


def test_natural_blackjack_after_dealer_peek() -> None:
    a = analyze(cards("A", "K"), cards("9"), RULES, UNIFORM)
    assert a.recommended == "STAND"
    assert a.recommended_ev == pytest.approx(1.5)
    assert a.summary.p_win == pytest.approx(1.0)
    assert a.summary.p_push == pytest.approx(0.0)
    assert a.dealer_natural_excluded == 0.0

    vs_ten = analyze(cards("A", "K"), cards("10"), RULES, UNIFORM)
    assert vs_ten.recommended_ev == pytest.approx(1.5)
    assert vs_ten.summary.p_win == pytest.approx(1.0)


def test_known_dealer_blackjack_and_player_bust() -> None:
    dealer_bj = analyze(cards("10", "9"), cards("A", "K"), RULES, UNIFORM)
    assert dealer_bj.recommended is None
    assert dealer_bj.summary.p_loss == 1.0
    dealer_bj_push = analyze(cards("A", "K"), cards("A", "Q"), RULES, UNIFORM)
    assert dealer_bj_push.summary.p_push == 1.0

    bust = analyze(cards("10", "9", "5"), cards("6"), RULES, UNIFORM)
    assert bust.recommended is None
    assert bust.summary.p_loss == 1.0
    assert bust.summary.p_bust == 1.0


# ---------------------------------------------------------------------------
# Visible-information boundary
# ---------------------------------------------------------------------------
def test_state_recommendation_ignores_hidden_dealer_card() -> None:
    state = GameState(AppSettings())
    state.add_card_to("player", "10")
    state.add_card_to("player", "6")
    state.add_card_to("dealer", "10")
    before = state.analysis()
    assert before is not None
    assert before.recommended == "SURRENDER"

    state.add_card_to("dealer", "7")  # hole card becomes visible/entered
    after = state.analysis()
    assert after is not None
    assert after.recommended == before.recommended
    assert after.recommended_ev == pytest.approx(before.recommended_ev)
    assert after.dealer_distribution.probs == before.dealer_distribution.probs


def test_final_dealer_hand_is_used_only_for_settlement() -> None:
    assert settled_result(cards("10", "6"), cards("10"), RULES) is None
    assert settled_result(cards("10", "6"), cards("10", "7"), RULES) == ("loss", -1.0)
    assert settled_result(cards("10", "8"), cards("10", "7"), RULES) == ("win", 1.0)
    assert settled_result(cards("10", "7"), cards("10", "7"), RULES) == ("push", 0.0)


def test_dealer_bust_is_a_win_and_dealer_natural_beats_non_natural_21() -> None:
    assert settled_result(cards("10", "9"), cards("6", "10", "9"), RULES) == ("win", 1.0)
    assert settled_result(cards("10", "9"), cards("A", "K"), RULES) == ("loss", -1.0)
    assert settled_result(cards("A", "K"), cards("6", "10", "9"), RULES) == ("win", 1.5)
