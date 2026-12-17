"""Regression tests for corrected SPLIT mathematics and post-split context."""

from __future__ import annotations

import pytest

from engine.analysis import HandContext, analyze, settled_result
from engine.cards import Card, RANKS
from engine.ev import EvCalculator
from engine.profile import ProbabilityProfile
from engine.rules import Rules


def cards(*ranks: str) -> list[Card]:
    return [Card(rank) for rank in ranks]


def profile_for(rank: str) -> ProbabilityProfile:
    weights = {key: 0.0 for key in RANKS}
    weights[rank] = 1.0
    return ProbabilityProfile(name=f"all {rank}s", weights=weights)


def value_of(result, action: str) -> float:
    return result.actions[action].ev


def test_total_split_limit_is_enforced_not_2_to_the_power():
    # Every drawn card is an 8 and the dealer's 6 draws only 8s, so the dealer
    # always busts.  Each player hand is 16 and wins one base unit.  With a
    # round-wide limit the maximum number of hands is max_splits + 1.
    profile = profile_for("8")
    for limit, expected in ((1, 2.0), (2, 3.0), (3, 4.0)):
        result = analyze(
            cards("8", "8"),
            cards("6"),
            Rules(max_splits=limit),
            profile,
        )
        assert result.actions["SPLIT"].available
        assert value_of(result, "SPLIT") == expected


def test_resplit_is_a_choice_and_can_be_declined():
    # With only 5s, every player hand totals 10 against the dealer's 21.
    # Continuing loses one unit.  Re-splitting would add another losing hand
    # and must not be forced when the total split budget allows it.
    profile = profile_for("5")
    for limit in (1, 2, 3):
        result = analyze(
            cards("5", "5"),
            cards("6"),
            Rules(max_splits=limit),
            profile,
        )
        assert result.actions["SPLIT"].available
        assert value_of(result, "SPLIT") == -2.0


def test_split_21_is_not_a_natural():
    rules = Rules()
    profile = ProbabilityProfile()
    normal = analyze(cards("A", "K"), cards("6"), rules, profile)
    split_21 = analyze(
        cards("A", "10"),
        cards("6"),
        rules,
        profile,
        context=HandContext(from_split=True, splits_used=1),
    )
    evaluator = EvCalculator(rules, profile, split_21.dealer_distribution)
    assert normal.recommended_ev == pytest.approx(1.5)
    assert split_21.recommended == "STAND"
    assert split_21.actions["STAND"].ev == pytest.approx(
        evaluator.ev_stand(21, natural=False)
    )
    assert split_21.actions["STAND"].ev != pytest.approx(
        evaluator.ev_stand(21, natural=True)
    )
    assert settled_result(cards("A", "10"), cards("10", "8"), rules, from_split=True) == (
        "win",
        1.0,
    )
    assert settled_result(cards("A", "10"), cards("10", "8"), rules) == ("win", 1.5)


def test_post_split_hand_disables_surrender_and_uses_das_for_doubling():
    base = analyze(
        cards("10", "6"),
        cards("10"),
        Rules(),
        ProbabilityProfile(),
        context=HandContext(from_split=True, splits_used=1),
    )
    assert not base.actions["SURRENDER"].available
    assert base.actions["DOUBLE"].available

    no_das = analyze(
        cards("10", "6"),
        cards("10"),
        Rules(double_after_split=False),
        ProbabilityProfile(),
        context=HandContext(from_split=True, splits_used=1),
    )
    assert not no_das.actions["DOUBLE"].available
    assert not no_das.actions["SURRENDER"].available


def test_split_aces_locked_hand_has_no_actions():
    locked = analyze(
        cards("A", "5"),
        cards("6"),
        Rules(hit_split_aces=False),
        ProbabilityProfile(),
        context=HandContext(
            from_split=True,
            splits_used=1,
            split_aces_locked=True,
        ),
    )
    assert locked.recommended is None
    assert not any(action.available for action in locked.actions.values())


def test_initial_ace_split_is_allowed_but_ace_resplit_requires_rule():
    no_resplit = Rules(resplit_aces=False)
    initial = analyze(cards("A", "A"), cards("6"), no_resplit, ProbabilityProfile())
    assert initial.actions["SPLIT"].available

    again = analyze(
        cards("A", "A"),
        cards("6"),
        no_resplit,
        ProbabilityProfile(),
        context=HandContext(from_split=True, splits_used=1),
    )
    assert not again.actions["SPLIT"].available

    with_resplit = analyze(
        cards("A", "A"),
        cards("6"),
        Rules(resplit_aces=True, hit_split_aces=True),
        ProbabilityProfile(),
        context=HandContext(from_split=True, splits_used=1),
    )
    assert with_resplit.actions["SPLIT"].available


def test_split_probability_summary_is_flagged_approximate():
    initial = analyze(cards("8", "8"), cards("6"), Rules(), ProbabilityProfile())
    assert initial.recommended == "SPLIT"
    assert initial.summary is not None
    assert initial.summary_approximate
    assert initial.actions["SPLIT"].summary_approximate
    assert not initial.actions["HIT"].summary_approximate

    ordinary = analyze(cards("10", "6"), cards("6"), Rules(), ProbabilityProfile())
    assert ordinary.recommended != "SPLIT"
    assert not ordinary.summary_approximate
    assert all(not action.summary_approximate for action in ordinary.actions.values())


def test_resplit_limit_is_round_wide():
    rules = Rules(max_splits=3)
    at_limit = analyze(
        cards("8", "8"),
        cards("6"),
        rules,
        ProbabilityProfile(),
        context=HandContext(from_split=True, splits_used=3),
    )
    assert not at_limit.actions["SPLIT"].available

    one_left = analyze(
        cards("8", "8"),
        cards("6"),
        rules,
        ProbabilityProfile(),
        context=HandContext(from_split=True, splits_used=2),
    )
    assert one_left.actions["SPLIT"].available
