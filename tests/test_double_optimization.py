"""DOUBLE recommendation, one-card probability and upcard-decisions tests."""

from __future__ import annotations

import pytest

from engine.analysis import HandContext, analyze
from engine.cards import Card
from engine.profile import ProbabilityProfile
from engine.rules import Rules


def cards(*ranks: str) -> list[Card]:
    return [Card(rank) for rank in ranks]


def analysis(player, upcard, rules=None):
    return analyze(
        cards(*player),
        cards(upcard),
        rules or Rules(),
        ProbabilityProfile(),
    )


def test_double_recommended_when_its_ev_is_highest():
    result = analysis(("5", "6"), "6")
    double = result.actions["DOUBLE"]
    others = [
        action.ev
        for name, action in result.actions.items()
        if name != "DOUBLE" and action.available
    ]
    assert result.recommended == "DOUBLE"
    assert double.available
    assert others
    assert double.ev > max(others)
    assert double.summary is not None


def test_hit_can_be_better_than_double():
    # Soft 13 against a 2: DOUBLE is legal, but HIT has the higher EV.
    result = analysis(("A", "2"), "2")
    assert result.actions["DOUBLE"].available
    assert result.actions["HIT"].available
    assert result.recommended == "HIT"
    assert result.actions["HIT"].ev > result.actions["DOUBLE"].ev


def test_stand_can_be_better_than_double():
    # Twenty against a 6: DOUBLE is legal, but STAND is far better.
    result = analysis(("10", "10"), "6")
    assert result.actions["DOUBLE"].available
    assert result.recommended == "STAND"
    assert result.actions["STAND"].ev > result.actions["DOUBLE"].ev


def test_visible_upcard_changes_the_double_decision():
    weak_dealer = analysis(("A", "2"), "6")
    strong_dealer = analysis(("A", "2"), "10")
    assert weak_dealer.recommended == "DOUBLE"
    assert strong_dealer.recommended == "HIT"
    assert weak_dealer.actions["DOUBLE"].ev > 0
    assert strong_dealer.actions["DOUBLE"].ev < 0


@pytest.mark.parametrize(
    ("player", "upcard", "expected"),
    [
        (("5", "6"), "6", "DOUBLE"),
        (("A", "2"), "2", "HIT"),
        (("10", "10"), "6", "STAND"),
    ],
)
def test_double_summary_matches_the_one_card_action(player, upcard, expected):
    result = analysis(player, upcard)
    assert result.recommended == expected
    double = result.actions["DOUBLE"]
    assert double.summary is not None
    summary = double.summary
    assert summary.p_win + summary.p_loss + summary.p_push == pytest.approx(1.0)
    assert all(
        0.0 <= value <= 1.0
        for value in (summary.p_win, summary.p_loss, summary.p_push, summary.p_bust)
    )


def test_double_bust_probability_is_computed_for_one_card_only():
    # Hard 16 against a 6: values 6,7,8,9 and ten-valued cards bust.
    result = analysis(("10", "6"), "6")
    double = result.actions["DOUBLE"]
    expected_bust = (1 + 1 + 1 + 1 + 4) / 13
    assert double.summary is not None
    assert double.summary.p_bust == pytest.approx(expected_bust)
    assert double.summary.p_win + double.summary.p_loss + double.summary.p_push == pytest.approx(1.0)


def test_double_disabled_by_table_rules():
    result = analysis(("5", "6"), "6", Rules(double_allowed=False))
    assert not result.actions["DOUBLE"].available
    assert result.actions["DOUBLE"].summary is None
    assert result.recommended != "DOUBLE"


def test_split_hand_double_respects_das():
    allowed = analyze(
        cards("10", "6"),
        cards("10"),
        Rules(double_after_split=True),
        ProbabilityProfile(),
        context=HandContext(from_split=True, splits_used=1),
    )
    blocked = analyze(
        cards("10", "6"),
        cards("10"),
        Rules(double_after_split=False),
        ProbabilityProfile(),
        context=HandContext(from_split=True, splits_used=1),
    )
    assert allowed.actions["DOUBLE"].available
    assert not blocked.actions["DOUBLE"].available
    assert blocked.actions["DOUBLE"].summary is None


def test_double_marks_summary_as_non_natural():
    result = analysis(("5", "6"), "6")
    double = result.actions["DOUBLE"]
    assert double.summary is not None
    assert double.summary.p_blackjack == 0.0
