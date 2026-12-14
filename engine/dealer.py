"""Exact dealer outcome distribution under independent draws."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Mapping

import numpy as np

from .cards import Card
from .hand import HandValue, add_value, hand_value
from .profile import ProbabilityProfile
from .rules import Rules

DealerKey = int | str


@dataclass
class DealerDistribution:
    """Probability distribution over final dealer outcomes.

    Keys ``17``..``21`` are totals, ``"bust"`` and ``"blackjack"`` are special.
    """

    probs: dict[DealerKey, float]
    known_cards: list[Card] = field(default_factory=list)
    total: int = 0
    soft: bool = False

    def probability(self, key: DealerKey) -> float:
        return float(self.probs.get(key, 0.0))

    @property
    def bust_probability(self) -> float:
        return self.probability("bust")

    @property
    def blackjack_probability(self) -> float:
        return self.probability("blackjack")

    @property
    def total_probabilities(self) -> dict[int, float]:
        return {k: v for k, v in self.probs.items() if isinstance(k, int)}

    def as_percent(self) -> dict[str, float]:
        labels = {17: "17", 18: "18", 19: "19", 20: "20", 21: "21",
                  "bust": "Bust", "blackjack": "Blackjack"}
        return {
            labels[key]: self.probs.get(key, 0.0) * 100.0
            for key in (17, 18, 19, 20, 21, "bust", "blackjack")
        }

    def mean_total(self) -> float:
        total = 0.0
        for key, prob in self.probs.items():
            if isinstance(key, int):
                total += key * prob
        return total


def dealer_distribution(
    cards: Iterable[Card],
    profile: ProbabilityProfile,
    rules: Rules,
) -> DealerDistribution:
    """Return the exact distribution of the dealer's final hand.

    Only the cards the user entered are used; every additional draw is
    independent with the profile distribution.
    """
    cards = list(cards)
    if not cards:
        raise ValueError("At least one dealer card is required")

    dist = profile.value_distribution()
    hv = hand_value(cards)
    memo: dict[tuple[int, bool, int], dict[DealerKey, float]] = {}

    def recurse(total: int, soft: bool, ncards: int) -> dict[DealerKey, float]:
        if total > 21:
            return {"bust": 1.0}
        if ncards == 2 and total == 21:
            return {"blackjack": 1.0}

        stand = total > 17 or (total == 17 and not (soft and rules.dealer_hits_soft_17))
        if stand or total >= 21:
            return {total: 1.0}

        key = (total, soft, min(ncards, 3))
        cached = memo.get(key)
        if cached is not None:
            return cached

        acc: dict[DealerKey, float] = {}
        for value in range(1, 11):
            p = float(dist[value])
            if p <= 0.0:
                continue
            new_total, new_soft = add_value(total, soft, value)
            sub = recurse(new_total, new_soft, ncards + 1)
            for outcome, prob in sub.items():
                acc[outcome] = acc.get(outcome, 0.0) + p * prob
        memo[key] = acc
        return acc

    probs = recurse(hv.total, hv.soft, hv.cards)
    total = sum(probs.values())
    if total > 0:
        probs = {k: v / total for k, v in probs.items()}
    return DealerDistribution(probs=probs, known_cards=cards, total=hv.total, soft=hv.soft)


__all__ = ["DealerDistribution", "DealerKey", "dealer_distribution"]
