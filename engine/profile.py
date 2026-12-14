"""Probability profiles for the independent-draw card model.

Default assumption (editable): every rank A,2..9,10,J,Q,K has equal mass.
That gives 1/13 per rank, i.e. 4/13 for the combined ten-valued group.
This is an explicit *assumption* about RADMIR card generation, not a verified
description of the server implementation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

import numpy as np

from .cards import RANKS, TEN_RANKS, rank_value

VALUE_CLASSES = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10)


@dataclass
class ProbabilityProfile:
    """Per-rank weights with normalized probabilities.

    Weights are arbitrary non-negative numbers; only their normalized values
    matter.  Profiles are persisted as weights so the user's edits round-trip
    without loss of precision.
    """

    name: str = "Default (uniform 1/13)"
    weights: dict[str, float] = field(default_factory=lambda: {r: 1.0 for r in RANKS})
    description: str = "Independent uniform ranks; ten cards = 4/13 combined."

    def __post_init__(self) -> None:
        cleaned: dict[str, float] = {}
        for rank in RANKS:
            value = self.weights.get(rank, self.weights.get(rank.upper(), 1.0))
            try:
                value = float(value)
            except (TypeError, ValueError):
                raise ValueError(f"Invalid weight for rank {rank}: {value!r}") from None
            if value < 0:
                raise ValueError(f"Probability weight for rank {rank} must be >= 0")
            cleaned[rank] = value
        # Reject unknown keys early so typos do not silently disappear.
        unknown = set(self.weights) - set(RANKS)
        if unknown:
            raise ValueError(f"Unknown ranks in profile: {sorted(unknown)}")
        if sum(cleaned.values()) <= 0:
            raise ValueError("Profile must contain at least one positive weight")
        self.weights = cleaned

    # ------------------------------------------------------------------
    def normalized(self) -> dict[str, float]:
        total = sum(self.weights.values())
        return {rank: weight / total for rank, weight in self.weights.items()}

    def rank_probability(self, rank: str) -> float:
        from .cards import normalize_rank

        return self.normalized()[normalize_rank(rank)]

    def value_distribution(self) -> np.ndarray:
        """Array of length 11 indexed by value class (1..10).

        Index 0 is unused and always 0.0.
        """
        dist = np.zeros(11, dtype=np.float64)
        for rank, weight in self.weights.items():
            dist[rank_value(rank)] += weight
        total = dist.sum()
        if total <= 0:
            raise ValueError("Profile has no probability mass")
        dist /= total
        return dist

    def ten_probability(self) -> float:
        return float(self.value_distribution()[10])

    def copy(self, *, name: str | None = None) -> "ProbabilityProfile":
        return ProbabilityProfile(
            name=name or self.name,
            weights=dict(self.weights),
            description=self.description,
        )

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "weights": dict(self.weights),
        }

    @classmethod
    def from_dict(cls, data: Mapping) -> "ProbabilityProfile":
        return cls(
            name=str(data.get("name", "Custom")),
            weights={str(k): float(v) for k, v in dict(data.get("weights", {})).items()}
            or {r: 1.0 for r in RANKS},
            description=str(data.get("description", "")),
        )

    @classmethod
    def uniform(cls, name: str = "Default (uniform 1/13)") -> "ProbabilityProfile":
        return cls(name=name)

    def summary(self) -> str:
        probs = self.normalized()
        ten = sum(probs[r] for r in TEN_RANKS)
        return (
            f"A..9: {probs['A'] * 100:.2f}% each | "
            f"ten-valued combined: {ten * 100:.2f}%"
        )


def default_profiles() -> dict[str, ProbabilityProfile]:
    return {ProbabilityProfile.uniform().name: ProbabilityProfile.uniform()}


__all__ = ["ProbabilityProfile", "default_profiles", "VALUE_CLASSES"]
