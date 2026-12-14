"""Blackjack mathematics engine (independent-draw RADMIR model).

The engine is deliberately free of GUI code so it can be tested and reused by
Stage 2 (screen capture / OCR).  Public entry points:

* :class:`engine.cards.Card`
* :class:`engine.rules.Rules`
* :class:`engine.profile.ProbabilityProfile`
* :func:`engine.analysis.analyze`
* :class:`engine.simulator.MonteCarloSimulator`
"""

from .cards import Card, RANKS, SUITS, rank_value
from .profile import ProbabilityProfile
from .rules import Rules
from .analysis import (
    Analysis,
    ActionEval,
    OutcomeProbs,
    analyze,
    dealer_hand_complete,
    settled_result,
)
from .simulator import MonteCarloSimulator, SimulationResult, SimulationCancelled

__all__ = [
    "Card",
    "RANKS",
    "SUITS",
    "rank_value",
    "ProbabilityProfile",
    "Rules",
    "Analysis",
    "ActionEval",
    "OutcomeProbs",
    "analyze",
    "dealer_hand_complete",
    "settled_result",
    "MonteCarloSimulator",
    "SimulationResult",
    "SimulationCancelled",
]
