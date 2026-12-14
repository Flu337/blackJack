"""Hand value calculation, ace handling and blackjack detection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .cards import Card, rank_value


@dataclass(frozen=True, slots=True)
class HandValue:
    total: int
    soft: bool
    aces: int
    cards: int

    @property
    def is_bust(self) -> bool:
        return self.total > 21

    @property
    def is_blackjack(self) -> bool:
        return self.cards == 2 and self.total == 21

    @property
    def is_soft(self) -> bool:
        return self.soft

    def label(self) -> str:
        if self.total > 21:
            return f"{self.total} (bust)"
        if self.is_blackjack:
            return "21 (blackjack)"
        return f"{self.total}{' soft' if self.soft else ''}"


def add_value(total: int, soft: bool, value: int) -> tuple[int, bool]:
    """Add one card value to a running total, handling aces.

    ``soft`` means an ace is currently counted as 11.
    """
    if value == 1:
        if not soft and total + 11 <= 21:
            return total + 11, True
        return total + 1, soft
    new_total = total + value
    if new_total > 21 and soft:
        return new_total - 10, False
    return new_total, soft


def total_values(values: Iterable[int]) -> tuple[int, bool]:
    """Compute (total, soft) from raw card values."""
    total = 0
    aces = 0
    for value in values:
        if value == 1:
            aces += 1
        else:
            total += value
    soft = False
    if aces and total + 11 + (aces - 1) <= 21:
        total += 11 + (aces - 1)
        soft = True
    else:
        total += aces
    return total, soft


def hand_value(cards: Iterable[Card]) -> HandValue:
    cards = list(cards)
    values = [c.value for c in cards]
    total, soft = total_values(values)
    return HandValue(
        total=total,
        soft=soft,
        aces=sum(1 for v in values if v == 1),
        cards=len(cards),
    )


def cards_from_ranks(ranks: Iterable[str]) -> list[Card]:
    return [Card(rank) for rank in ranks]


def hand_from_ranks(ranks: Iterable[str]) -> HandValue:
    return hand_value(cards_from_ranks(ranks))


def is_blackjack(cards: Iterable[Card]) -> bool:
    return hand_value(cards).is_blackjack


def is_bust(cards: Iterable[Card]) -> bool:
    return hand_value(cards).is_bust


def best_total(values: Iterable[int]) -> tuple[int, bool]:
    """Convenience alias operating directly on value classes."""
    return total_values(values)


__all__ = [
    "HandValue",
    "add_value",
    "total_values",
    "hand_value",
    "hand_from_ranks",
    "is_blackjack",
    "is_bust",
    "best_total",
    "cards_from_ranks",
]
