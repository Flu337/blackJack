"""Card primitives for the independent-draw model."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

RANKS: tuple[str, ...] = (
    "A",
    "2",
    "3",
    "4",
    "5",
    "6",
    "7",
    "8",
    "9",
    "10",
    "J",
    "Q",
    "K",
)

# Spade, heart, diamond, club - used for display only.
SUITS: tuple[str, ...] = ("\u2660", "\u2665", "\u2666", "\u2663")

TEN_RANKS: tuple[str, ...] = ("10", "J", "Q", "K")

_RANK_ALIASES = {
    "A": "A",
    "ACE": "A",
    "1": "A",
    "T": "10",
    "10": "10",
    "J": "J",
    "JACK": "J",
    "Q": "Q",
    "QUEEN": "Q",
    "K": "K",
    "KING": "K",
}


def normalize_rank(rank: str) -> str:
    """Return the canonical rank string or raise ``ValueError``."""
    key = str(rank).strip().upper()
    if key in _RANK_ALIASES:
        return _RANK_ALIASES[key]
    if key.isdigit() and 2 <= int(key) <= 9:
        return key
    raise ValueError(f"Unknown card rank: {rank!r}")


def rank_value(rank: str) -> int:
    """Blackjack value class: Ace=1, 2-9 face value, ten cards=10."""
    canonical = normalize_rank(rank)
    if canonical == "A":
        return 1
    if canonical in TEN_RANKS:
        return 10
    return int(canonical)


@dataclass(frozen=True, slots=True)
class Card:
    """A card.  Suit is cosmetic and never affects the mathematics."""

    rank: str
    suit: str | None = field(default=None, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "rank", normalize_rank(self.rank))

    @property
    def value(self) -> int:
        return rank_value(self.rank)

    @property
    def label(self) -> str:
        return self.rank

    @property
    def is_ace(self) -> bool:
        return self.rank == "A"

    @property
    def is_ten(self) -> bool:
        return self.value == 10

    def to_dict(self) -> dict[str, str | None]:
        return {"rank": self.rank, "suit": self.suit}

    @classmethod
    def from_dict(cls, data: dict) -> "Card":
        return cls(str(data["rank"]), data.get("suit"))

    @classmethod
    def from_rank(cls, rank: str, *, suit: str | None = None) -> "Card":
        return cls(normalize_rank(rank), suit)

    @classmethod
    def random(cls) -> "Card":
        return cls(random.choice(RANKS), random.choice(SUITS))

    def __str__(self) -> str:  # pragma: no cover - cosmetic
        return self.rank


def make_cards(ranks: str | list[str] | tuple[str, ...]) -> list[Card]:
    """Build cards from e.g. ``"A5"`` or ``["A", "K"]``."""
    if isinstance(ranks, str):
        tokens = ranks.split()
        if len(tokens) <= 1:
            tokens = list(ranks)
    else:
        tokens = list(ranks)
    return [Card(normalize_rank(t)) for t in tokens]
