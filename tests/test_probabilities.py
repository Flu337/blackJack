import math

import pytest

from engine.cards import Card, RANKS
from engine.dealer import dealer_distribution
from engine.profile import ProbabilityProfile
from engine.rules import Rules


def test_default_profile_normalized():
    profile = ProbabilityProfile()
    probs = profile.normalized()
    assert set(probs) == set(RANKS)
    assert math.isclose(sum(probs.values()), 1.0, rel_tol=1e-12)
    assert math.isclose(probs["A"], 1 / 13)
    assert math.isclose(probs["10"], 1 / 13)
    assert math.isclose(sum(probs[r] for r in ("10", "J", "Q", "K")), 4 / 13)
    assert math.isclose(profile.ten_probability(), 4 / 13)


def test_value_distribution_shape():
    dist = ProbabilityProfile().value_distribution()
    assert dist.shape == (11,)
    assert dist[0] == 0.0
    assert math.isclose(dist.sum(), 1.0)
    assert math.isclose(dist[1], 1 / 13)
    assert math.isclose(dist[10], 4 / 13)


def test_custom_profile_normalizes():
    weights = {r: 0.0 for r in RANKS}
    weights["A"] = 2.0
    weights["10"] = 6.0
    profile = ProbabilityProfile(name="Custom", weights=weights)
    dist = profile.value_distribution()
    assert math.isclose(dist[1], 0.25)
    assert math.isclose(dist[10], 0.75)
    assert math.isclose(dist.sum(), 1.0)


def test_negative_weight_rejected():
    weights = {r: 1.0 for r in RANKS}
    weights["A"] = -1
    with pytest.raises(ValueError):
        ProbabilityProfile(weights=weights)


@pytest.mark.parametrize("cards", [["A"], ["2"], ["6"], ["10"], ["K"], ["7", "7"]])
def test_dealer_distribution_sums_to_one(cards):
    rules = Rules()
    dist = dealer_distribution([Card(c) for c in cards], ProbabilityProfile(), rules)
    assert math.isclose(sum(dist.probs.values()), 1.0, rel_tol=1e-9)
    assert all(p >= 0 for p in dist.probs.values())


def test_dealer_six_bust_probability():
    dist = dealer_distribution([Card("6")], ProbabilityProfile(), Rules())
    assert math.isclose(dist.bust_probability, 0.4232, abs_tol=0.002)


def test_dealer_upcard_ten_blackjack_probability():
    dist = dealer_distribution([Card("10")], ProbabilityProfile(), Rules())
    # A ten upcard needs an ace in the hole for a blackjack.
    assert math.isclose(dist.blackjack_probability, 1 / 13, abs_tol=1e-9)


def test_dealer_upcard_ace_blackjack_probability():
    dist = dealer_distribution([Card("A")], ProbabilityProfile(), Rules())
    assert math.isclose(dist.blackjack_probability, 4 / 13, abs_tol=1e-9)


def test_dealer_known_blackjack():
    dist = dealer_distribution([Card("A"), Card("K")], ProbabilityProfile(), Rules())
    assert math.isclose(dist.blackjack_probability, 1.0)


def test_dealer_known_20_is_deterministic():
    dist = dealer_distribution([Card("10"), Card("Q")], ProbabilityProfile(), Rules())
    assert math.isclose(dist.probability(20), 1.0)
    assert set(dist.probs) == {20}


def test_h17_changes_soft_seventeen():
    cards = [Card("A"), Card("6")]
    s17 = dealer_distribution(cards, ProbabilityProfile(), Rules(dealer_hits_soft_17=False))
    h17 = dealer_distribution(cards, ProbabilityProfile(), Rules(dealer_hits_soft_17=True))
    assert math.isclose(s17.probability(17), 1.0)
    assert h17.probability(17) < 1.0
    assert math.isclose(sum(h17.probs.values()), 1.0)


def test_all_tens_profile_makes_player_bust():
    weights = {r: 0.0 for r in RANKS}
    weights["10"] = 1.0
    profile = ProbabilityProfile(name="All tens", weights=weights)
    dist = dealer_distribution([Card("2")], profile, Rules())
    # Dealer 2 + 10 = 12, then always draws 10 -> bust.
    assert math.isclose(dist.bust_probability, 1.0)


def test_dealer_soft_17_hit_counts():
    dist = dealer_distribution([Card("A")], ProbabilityProfile(), Rules(dealer_hits_soft_17=True))
    assert math.isclose(sum(dist.probs.values()), 1.0)
    assert dist.probability("bust") > 0
