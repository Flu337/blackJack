"""Vectorised Monte Carlo simulation of independent-draw blackjack rounds."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable, Iterable

import numpy as np

from .cards import Card
from .ev import ACTIONS, EvCalculator, analyze
from .hand import add_value, hand_value
from .profile import ProbabilityProfile
from .rules import Rules

ProgressCallback = Callable[[int, int], None]
CancelCallback = Callable[[], bool]

DEFAULT_SAMPLE_SIZES = (10_000, 50_000, 100_000, 250_000, 500_000, 1_000_000)
CHUNK_SIZE = 50_000


class SimulationCancelled(Exception):
    """Raised when the user cancels a running simulation."""


@dataclass
class SimulationResult:
    action: str
    samples: int
    ev: float
    std_error: float
    p_win: float
    p_loss: float
    p_push: float
    p_bust: float
    mean_total: float
    elapsed: float
    seed: int | None = None
    note: str = ""


def _draw(rng: np.random.Generator, n: int, cumulative: np.ndarray) -> np.ndarray:
    """Draw n value classes 1..10 from the probability profile."""
    return np.searchsorted(cumulative, rng.random(n), side="right") + 1


def _add_cards(
    totals: np.ndarray, soft: np.ndarray, values: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Vectorised equivalent of :func:`engine.hand.add_value`."""
    aces = values == 1
    new_totals = np.where(aces, totals, totals + values)
    new_soft = soft.copy()
    ace_eleven = aces & ~soft & (new_totals + 11 <= 21)
    new_totals = np.where(ace_eleven, new_totals + 11, np.where(aces, new_totals + 1, new_totals))
    new_soft = np.where(ace_eleven, True, new_soft)
    over = new_totals > 21
    reduce = over & new_soft
    new_totals = np.where(reduce, new_totals - 10, new_totals)
    new_soft = np.where(reduce, False, new_soft)
    return new_totals, new_soft


def _build_policy(ev: EvCalculator, rules: Rules) -> np.ndarray:
    """Decision table indexed by [total, soft, can_double] -> 0 stand, 1 hit, 2 double."""
    table = np.zeros((23, 2, 2), dtype=np.int8)
    for total in range(2, 22):
        for soft in (0, 1):
            stand = ev.ev_stand(total, False)
            hit = ev.ev_hit(total, bool(soft))
            for can_double in (0, 1):
                decision = 0 if stand >= hit else 1
                if can_double and rules.double_allowed and total < 21:
                    double = ev.ev_double(total, soft)
                    if double > max(stand, hit):
                        decision = 2
                table[total, soft, can_double] = decision
    return table


def _finish_hands(
    totals: np.ndarray,
    soft: np.ndarray,
    ncards: np.ndarray,
    can_double: np.ndarray,
    force_stand: np.ndarray,
    policy: np.ndarray,
    rng: np.random.Generator,
    cumulative: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Play hands to completion with optimal hit/stand/double decisions.

    Returns ``(final_totals, stakes)`` where a bust is recorded as total 22.
    """
    final = totals.copy()
    stakes = np.ones(len(totals), dtype=np.int64)
    active = totals <= 21
    final[~active] = 22
    guard = 0
    while active.any() and guard < 32:
        guard += 1
        idx = np.flatnonzero(active)
        t = totals[idx]
        s = soft[idx]
        can = can_double[idx]
        decisions = policy[np.clip(t, 0, 22), s.astype(np.int8), can.astype(np.int8)]
        decisions = np.where(force_stand[idx] | (t >= 21), 0, decisions)

        stand_idx = idx[decisions == 0]
        if stand_idx.size:
            final[stand_idx] = totals[stand_idx]
            active[stand_idx] = False

        double_idx = idx[decisions == 2]
        if double_idx.size:
            values = _draw(rng, double_idx.size, cumulative)
            new_totals, _ = _add_cards(totals[double_idx], soft[double_idx], values)
            final[double_idx] = np.where(new_totals > 21, 22, new_totals)
            stakes[double_idx] = 2
            active[double_idx] = False

        hit_idx = idx[decisions == 1]
        if hit_idx.size:
            values = _draw(rng, hit_idx.size, cumulative)
            new_totals, new_soft = _add_cards(totals[hit_idx], soft[hit_idx], values)
            totals[hit_idx] = new_totals
            soft[hit_idx] = new_soft
            ncards[hit_idx] += 1
            can_double[hit_idx] = False
            busted = new_totals > 21
            if busted.any():
                bust_idx = hit_idx[busted]
                final[bust_idx] = 22
                active[bust_idx] = False
    return final, stakes


def _dealer_totals(
    rng: np.random.Generator,
    starts: tuple[np.ndarray, np.ndarray, np.ndarray],
    rules: Rules,
    cumulative: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    totals, soft, ncards = (a.copy() for a in starts)
    active = ~((ncards == 2) & (totals == 21))
    guard = 0
    while active.any() and guard < 32:
        guard += 1
        stop = (
            (totals > 17)
            | ((totals == 17) & ~(soft & rules.dealer_hits_soft_17))
            | (totals >= 21)
        )
        active &= ~stop
        idx = np.flatnonzero(active)
        if idx.size == 0:
            break
        values = _draw(rng, idx.size, cumulative)
        totals[idx], soft[idx] = _add_cards(totals[idx], soft[idx], values)
        ncards[idx] += 1
        busted = totals[idx] > 21
        if busted.any():
            active[idx[busted]] = False
    is_blackjack = (ncards == 2) & (totals == 21)
    return np.where(totals > 21, 22, totals), is_blackjack


def _payoffs(
    player_totals: np.ndarray,
    natural: np.ndarray,
    dealer_totals: np.ndarray,
    dealer_blackjack: np.ndarray,
    stakes: np.ndarray,
    payout: float,
) -> np.ndarray:
    player_bust = player_totals > 21
    dealer_bust = (dealer_totals > 21) & ~dealer_blackjack
    win_amount = stakes * np.where(natural, payout, 1.0)
    lose_amount = -stakes.astype(np.float64)
    payoff = np.zeros(len(player_totals), dtype=np.float64)
    # Order matters: later conditions override earlier ones.
    payoff = np.where(player_bust, lose_amount, payoff)
    payoff = np.where(~player_bust & dealer_blackjack & natural, 0.0, payoff)
    payoff = np.where(~player_bust & dealer_blackjack & ~natural, lose_amount, payoff)
    payoff = np.where(~player_bust & ~dealer_blackjack & dealer_bust, win_amount, payoff)
    compare = ~player_bust & ~dealer_blackjack & ~dealer_bust
    payoff = np.where(compare & (player_totals > dealer_totals), win_amount, payoff)
    payoff = np.where(compare & (player_totals < dealer_totals), lose_amount, payoff)
    payoff = np.where(compare & (player_totals == dealer_totals), 0.0, payoff)
    return payoff


class MonteCarloSimulator:
    """Monte Carlo evaluator sharing the exact engine's rules and profile."""

    def __init__(self, rules: Rules, profile: ProbabilityProfile) -> None:
        self.rules = rules
        self.profile = profile

    # ------------------------------------------------------------------
    def simulate(
        self,
        player_cards: Iterable[Card],
        dealer_cards: Iterable[Card],
        *,
        action: str | None = None,
        samples: int = 50_000,
        seed: int | None = None,
        progress: ProgressCallback | None = None,
        cancel: CancelCallback | None = None,
    ) -> SimulationResult:
        player_cards = list(player_cards)
        dealer_cards = list(dealer_cards)
        if samples <= 0:
            raise ValueError("Sample count must be positive")
        if not player_cards:
            raise ValueError("Player has no cards")
        if not dealer_cards:
            raise ValueError("Dealer upcard is required")

        analysis = analyze(player_cards, dealer_cards, self.rules, self.profile)
        if action is None:
            if analysis.recommended is None:
                raise ValueError("No recommendation available for this hand")
            action = analysis.recommended
        action = action.upper()
        if action not in ACTIONS:
            raise ValueError(f"Unknown action: {action}")
        if not analysis.actions[action].available:
            raise ValueError(
                f"Action {action} is not available: {analysis.actions[action].reason}"
            )

        seed = int(np.random.SeedSequence().entropy) if seed is None else int(seed)
        rng = np.random.default_rng(seed)
        cumulative = np.cumsum(self.profile.value_distribution()[1:])
        cumulative[-1] = 1.0

        start = time.perf_counter()
        payer = hand_value(player_cards)
        dealer_hv = hand_value(dealer_cards)
        total_payoff = 0.0
        total_payoff_sq = 0.0
        wins = losses = pushes = busts = 0
        total_sum = 0.0
        done = 0
        natural_start = payer.is_blackjack and action == "STAND"

        if action == "SURRENDER":
            payout = self.rules.surrender_ev
            return SimulationResult(
                action=action,
                samples=samples,
                ev=payout,
                std_error=0.0,
                p_win=0.0,
                p_loss=1.0,
                p_push=0.0,
                p_bust=0.0,
                mean_total=float(payer.total),
                elapsed=time.perf_counter() - start,
                seed=seed,
                note="Deterministic surrender: lose the configured fraction.",
            )

        ev_calc = EvCalculator(self.rules, self.profile, analysis.dealer_distribution)
        policy = _build_policy(ev_calc, self.rules)
        is_split = action == "SPLIT"
        pair_value = player_cards[0].value if is_split else 0
        split_aces_frozen = is_split and pair_value == 1 and not self.rules.hit_split_aces
        split_double = is_split and self.rules.double_after_split and self.rules.double_allowed

        while done < samples:
            if cancel is not None and cancel():
                raise SimulationCancelled("Simulation cancelled by user")
            n = min(CHUNK_SIZE, samples - done)
            dealer_starts = (
                np.full(n, dealer_hv.total, dtype=np.int64),
                np.full(n, dealer_hv.soft, dtype=bool),
                np.full(n, dealer_hv.cards, dtype=np.int64),
            )
            d_totals, d_bj = _dealer_totals(rng, dealer_starts, self.rules, cumulative)
            if analysis.dealer_natural_excluded > 0.0:
                # A peek means only rounds without a dealer natural reach a
                # player decision.  Rejection-sample that branch so the Monte
                # Carlo distribution matches the exact conditional EV.
                attempts = 0
                while d_bj.any():
                    attempts += 1
                    if attempts > 1_000:
                        raise RuntimeError(
                            "Could not sample a dealer hand without blackjack"
                        )
                    mask = d_bj
                    count = int(mask.sum())
                    redraw_starts = (
                        np.full(count, dealer_hv.total, dtype=np.int64),
                        np.full(count, dealer_hv.soft, dtype=bool),
                        np.full(count, dealer_hv.cards, dtype=np.int64),
                    )
                    redraw_totals, redraw_bj = _dealer_totals(
                        rng, redraw_starts, self.rules, cumulative
                    )
                    d_totals[mask] = redraw_totals
                    d_bj[mask] = redraw_bj
            if is_split:
                # Both split hands of a sample share the same dealer hand.
                d_totals = np.concatenate((d_totals, d_totals))
                d_bj = np.concatenate((d_bj, d_bj))

            if action == "STAND":
                p_totals = np.full(n, payer.total, dtype=np.int64)
                p_soft = np.full(n, payer.soft, dtype=bool)
                p_ncards = np.full(n, payer.cards, dtype=np.int64)
                natural = np.full(n, natural_start, dtype=bool)
                stakes = np.ones(n, dtype=np.int64)
            elif action == "DOUBLE":
                values = _draw(rng, n, cumulative)
                p_totals, _ = _add_cards(
                    np.full(n, payer.total, dtype=np.int64),
                    np.full(n, payer.soft, dtype=bool),
                    values,
                )
                p_totals = np.where(p_totals > 21, 22, p_totals)
                natural = np.zeros(n, dtype=bool)
                stakes = np.full(n, 2, dtype=np.int64)
            elif action == "HIT":
                values = _draw(rng, n, cumulative)
                t, s = _add_cards(
                    np.full(n, payer.total, dtype=np.int64),
                    np.full(n, payer.soft, dtype=bool),
                    values,
                )
                t = np.where(t > 21, 22, t)
                p_totals, stakes = _finish_hands(
                    t,
                    s,
                    np.full(n, payer.cards + 1, dtype=np.int64),
                    np.zeros(n, dtype=bool),
                    np.zeros(n, dtype=bool),
                    policy,
                    rng,
                    cumulative,
                )
                natural = np.zeros(n, dtype=bool)
            else:  # SPLIT
                count = 2 * n
                values = _draw(rng, count, cumulative)
                start_total = np.full(count, 11 if pair_value == 1 else pair_value, dtype=np.int64)
                start_soft = np.full(count, pair_value == 1, dtype=bool)
                t, s = _add_cards(start_total, start_soft, values)
                t = np.where(t > 21, 22, t)
                p_totals, stakes = _finish_hands(
                    t,
                    s,
                    np.full(count, 2, dtype=np.int64),
                    np.full(count, bool(split_double), dtype=bool),
                    np.full(count, split_aces_frozen, dtype=bool),
                    policy,
                    rng,
                    cumulative,
                )
                natural = np.zeros(count, dtype=bool)

            payoff = _payoffs(p_totals, natural, d_totals, d_bj, stakes, self.rules.blackjack_payout)
            if is_split:
                payoff = payoff.reshape(2, n).sum(axis=0)
                hand_totals = p_totals.reshape(2, n)
                busted = (hand_totals > 21).any(axis=0)
                total_sum += float(hand_totals.mean(axis=0).sum())
                busts += int(busted.sum())
            else:
                total_sum += float(p_totals.sum())
                busts += int((p_totals > 21).sum())

            wins += int((payoff > 0).sum())
            losses += int((payoff < 0).sum())
            pushes += int((payoff == 0).sum())
            total_payoff += float(payoff.sum())
            total_payoff_sq += float((payoff * payoff).sum())
            done += n
            if progress is not None:
                progress(done, samples)

        mean = total_payoff / samples
        variance = max(0.0, total_payoff_sq / samples - mean * mean)
        stderr = float(np.sqrt(variance / samples))
        note = "Independent draws from the active probability profile."
        if is_split:
            note += " Split simulation does not re-split; exact EV includes configured re-splits."
        return SimulationResult(
            action=action,
            samples=samples,
            ev=mean,
            std_error=stderr,
            p_win=wins / samples,
            p_loss=losses / samples,
            p_push=pushes / samples,
            p_bust=busts / samples,
            mean_total=total_sum / samples,
            elapsed=time.perf_counter() - start,
            seed=seed,
            note=note,
        )


__all__ = [
    "DEFAULT_SAMPLE_SIZES",
    "MonteCarloSimulator",
    "SimulationResult",
    "SimulationCancelled",
]
