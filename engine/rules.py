"""Configurable table rules.

RADMIR's real rules are not publicly documented by this project.  Every rule
below is an assumption the user can change; the engine never invents a rule.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from typing import Any, Mapping


@dataclass
class Rules:
    dealer_hits_soft_17: bool = False
    blackjack_payout: float = 1.5
    double_allowed: bool = True
    double_after_split: bool = True
    split_allowed: bool = True
    max_splits: int = 3
    hit_split_aces: bool = False
    resplit_aces: bool = False
    surrender_allowed: bool = True
    surrender_fraction: float = 0.5
    dealer_peek: bool = True

    def validate(self) -> "Rules":
        if not -1.0 <= self.blackjack_payout <= 10.0:
            raise ValueError("Blackjack payout must be between -1 and 10")
        if not 0 <= self.max_splits <= 8:
            raise ValueError("Max splits must be between 0 and 8")
        if not 0.0 <= self.surrender_fraction <= 1.0:
            raise ValueError("Surrender fraction must be between 0 and 1")
        return self

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Rules":
        known = {f.name for f in fields(cls)}
        filtered = {k: v for k, v in dict(data).items() if k in known}
        instance = cls(**filtered)
        return instance.validate()

    @property
    def surrender_ev(self) -> float:
        return -float(self.surrender_fraction)

    def describe(self) -> str:
        s17 = "H17" if self.dealer_hits_soft_17 else "S17"
        return (
            f"{s17}, BJ {self.blackjack_payout:g}:1, "
            f"double {'on' if self.double_allowed else 'off'}"
            f"{', DAS' if self.double_after_split else ''}, "
            f"split {self.max_splits}x"
            f"{', surrender' if self.surrender_allowed else ''}"
        )


__all__ = ["Rules"]
