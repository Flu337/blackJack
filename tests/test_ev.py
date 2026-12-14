import math

import pytest

from engine.cards import Card
from engine.profile import ProbabilityProfile
from engine.analysis import analyze, settled_result, dealer_hand_complete
from engine.rules import Rules

RULES = Rules()


def cards(*ranks):
    return [Card(r) for r in ranks]


def test_stand_on_twenty():
    a = analyze(cards("10", "Q"), cards("6"), RULES, ProbabilityProfile())
    assert a.recommended == "STAND"
    assert a.recommended_ev > 0.5
    assert a.actions["HIT"].available
    assert a.actions["STAND"].available


def test_double_on_eleven_vs_six():
    a = analyze(cards("5", "6"), cards("6"), RULES, ProbabilityProfile())
    assert a.recommended == "DOUBLE"
    assert a.actions["DOUBLE"].available
    assert a.actions["DOUBLE"].ev > a.actions["HIT"].ev


def test_surrender_available_and_best_on_hard_sixteen_vs_ten():
    a = analyze(cards("10", "6"), cards("10"), RULES, ProbabilityProfile())
    assert a.actions["SURRENDER"].available
    assert a.recommended == "SURRENDER"
    assert math.isclose(a.recommended_ev, -0.5)


def test_surrender_disabled():
    rules = Rules(surrender_allowed=False)
    a = analyze(cards("10", "6"), cards("10"), rules, ProbabilityProfile())
    assert not a.actions["SURRENDER"].available
    assert a.recommended in {"HIT", "STAND"}


def test_split_availability_and_rules():
    a = analyze(cards("8", "8"), cards("6"), RULES, ProbabilityProfile())
    assert a.actions["SPLIT"].available
    assert a.actions["SPLIT"].ev > -2
    disabled = analyze(cards("8", "8"), cards("6"),
                       Rules(split_allowed=False), ProbabilityProfile())
    assert not disabled.actions["SPLIT"].available


def test_ten_value_cards_can_split():
    a = analyze(cards("10", "K"), cards("6"), RULES, ProbabilityProfile())
    assert a.actions["SPLIT"].available


def test_non_pair_cannot_split():
    a = analyze(cards("8", "7"), cards("6"), RULES, ProbabilityProfile())
    assert not a.actions["SPLIT"].available


def test_double_disabled():
    a = analyze(cards("5", "6"), cards("6"), Rules(double_allowed=False), ProbabilityProfile())
    assert not a.actions["DOUBLE"].available
    assert a.recommended in {"HIT", "STAND"}


def test_blackjack_payout_value():
    natural = analyze(cards("A", "K"), cards("6"), RULES, ProbabilityProfile())
    assert natural.player.is_blackjack
    assert natural.recommended == "STAND"
    assert math.isclose(natural.recommended_ev, 1.5, abs_tol=1e-9)

    vs_ten = analyze(cards("A", "K"), cards("10"), RULES, ProbabilityProfile())
    # Default rules peek: the decision is conditioned on no dealer natural,
    # so the natural pays 3:2.  Without a peek, the 1/13 dealer blackjack
    # branch pushes and the unconditional EV drops.
    assert math.isclose(vs_ten.recommended_ev, 1.5, abs_tol=1e-9)
    vs_ten_no_peek = analyze(
        cards("A", "K"), cards("10"), Rules(dealer_peek=False), ProbabilityProfile()
    )
    assert math.isclose(vs_ten_no_peek.recommended_ev, 1.5 * 12 / 13, abs_tol=1e-9)


def test_dealer_peek_conditions_probabilities():
    peek = analyze(cards("10", "7"), cards("10"), RULES, ProbabilityProfile())
    assert peek.dealer_natural_excluded > 0
    assert math.isclose(sum(peek.dealer_distribution.probs.values()), 1.0, abs_tol=1e-9)
    assert peek.dealer_distribution.blackjack_probability == 0.0
    assert math.isclose(peek.summary.p_win + peek.summary.p_loss + peek.summary.p_push, 1.0)

    no_peek = analyze(
        cards("10", "7"), cards("10"), Rules(dealer_peek=False), ProbabilityProfile()
    )
    assert no_peek.dealer_natural_excluded == 0.0
    assert math.isclose(
        no_peek.dealer_distribution.blackjack_probability, 1 / 13, abs_tol=1e-9
    )


def test_pair_of_eights_splits_against_ace_after_peek():
    a = analyze(cards("8", "8"), cards("A"), RULES, ProbabilityProfile())
    assert a.recommended == "SPLIT"
    assert a.actions["SPLIT"].ev > a.actions["SURRENDER"].ev


def test_dealer_known_blackjack():
    a = analyze(cards("10", "9"), cards("A", "K"), RULES, ProbabilityProfile())
    assert a.recommended is None
    assert not any(action.available for action in a.actions.values())
    assert a.summary.p_win == 0.0
    assert a.summary.p_loss == 1.0
    assert a.summary.p_push == 0.0

    # A player natural only pushes against the dealer natural.
    push = analyze(cards("A", "K"), cards("A", "Q"), RULES, ProbabilityProfile())
    assert push.recommended is None
    assert push.summary.p_loss == 0.0
    assert push.summary.p_push == 1.0


def test_player_bust():
    a = analyze(cards("10", "9", "5"), cards("6"), RULES, ProbabilityProfile())
    assert a.player.is_bust
    assert a.recommended is None
    assert a.summary.p_bust == 1.0


def test_immediate_bust_probability_hard_sixteen():
    a = analyze(cards("10", "6"), cards("6"), Rules(surrender_allowed=False),
                ProbabilityProfile())
    # Values 6,7,8,9 (4/13) and 10 (4/13) bust a hard 16.
    assert math.isclose(a.immediate_bust, 8 / 13, abs_tol=1e-12)


def test_outcome_probabilities_sum_to_one():
    a = analyze(cards("9", "7"), cards("5"), RULES, ProbabilityProfile())
    s = a.summary
    assert math.isclose(s.p_win + s.p_loss + s.p_push, 1.0, abs_tol=1e-9)


def test_dealer_bust_probability_exposed():
    a = analyze(cards("10", "6"), cards("6"), RULES, ProbabilityProfile())
    assert math.isclose(a.dealer_distribution.bust_probability, 0.4232, abs_tol=0.002)


def test_action_evs_reasonable():
    a = analyze(cards("10", "5"), cards("10"), RULES, ProbabilityProfile())
    for action in a.actions.values():
        if action.available:
            assert -3.0 <= action.ev <= 2.0
    assert a.actions["STAND"].ev < 0


def test_split_ev_is_not_fake():
    # Two 8s against a 6 should be worth less than standing on 16 but more than -2.
    a = analyze(cards("8", "8"), cards("6"), RULES, ProbabilityProfile())
    assert -2.0 < a.actions["SPLIT"].ev < 1.5


def test_soft_aces_are_playable():
    a = analyze(cards("A", "7"), cards("9"), RULES, ProbabilityProfile())
    assert a.player.soft
    assert a.player.total == 18
    assert a.recommended in {"HIT", "STAND", "DOUBLE"}


def test_settled_result():
    assert settled_result(cards("10", "9"), cards("10", "8"), RULES) == ("win", 1.0)
    assert settled_result(cards("10", "9"), cards("10", "9"), RULES) == ("push", 0.0)
    assert settled_result(cards("10", "8"), cards("10", "9"), RULES) == ("loss", -1.0)
    assert settled_result(cards("10", "6"), cards("10", "Q"), RULES) == ("loss", -1.0)
    assert settled_result(cards("A", "K"), cards("10", "Q"), RULES) == ("win", 1.5)
    assert settled_result(cards("10", "9"), cards("6"), RULES) is None


def test_dealer_completion_detection():
    assert dealer_hand_complete(cards("10", "Q"), RULES)
    assert dealer_hand_complete(cards("6", "10", "5"), RULES)
    assert not dealer_hand_complete(cards("6"), RULES)
    assert not dealer_hand_complete(cards("2", "3"), RULES)
    assert dealer_hand_complete(cards("A", "6"), Rules(dealer_hits_soft_17=False))
    assert not dealer_hand_complete(cards("A", "6"), Rules(dealer_hits_soft_17=True))
