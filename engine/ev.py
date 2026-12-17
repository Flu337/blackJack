"""Exact expected-value engine and recommendation logic.

All values are in units of the original bet.  Cards are drawn independently
from the configured probability profile; previously seen cards never alter the
distribution (no card removal / counting).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from .cards import Card
from .dealer import DealerDistribution, DealerKey, dealer_distribution
from .hand import HandValue, add_value, hand_value
from .profile import ProbabilityProfile
from .rules import Rules

ACTIONS = ("HIT", "STAND", "DOUBLE", "SPLIT", "SURRENDER")
BUST_TOTAL = 22  # sentinel total used in distributions


@dataclass(frozen=True)
class HandContext:
    """Optional context for a player hand after it has been split.

    The default context preserves the initial two-card-hand behaviour used by
    the single-hand analysis tools.  Split hands differ in three important
    ways: a two-card 21 is not a natural, surrender is no longer available, and
    doubling depends on the double-after-split rule.  The split counter is a
    round-wide count, not a per-hand depth.
    """

    from_split: bool = False
    splits_used: int = 0
    split_aces_locked: bool = False


@dataclass(frozen=True)
class OutcomeProbs:
    """Probabilities describing a round/hand result."""

    p_win: float = 0.0
    p_loss: float = 0.0
    p_push: float = 0.0
    p_bust: float = 0.0
    p17: float = 0.0
    p18: float = 0.0
    p19: float = 0.0
    p20: float = 0.0
    p21: float = 0.0
    p_blackjack: float = 0.0

    def percentages(self) -> dict[str, float]:
        return {
            "Win": self.p_win * 100.0,
            "Loss": self.p_loss * 100.0,
            "Push": self.p_push * 100.0,
            "Bust": self.p_bust * 100.0,
            "17": self.p17 * 100.0,
            "18": self.p18 * 100.0,
            "19": self.p19 * 100.0,
            "20": self.p20 * 100.0,
            "21": self.p21 * 100.0,
        }


@dataclass
class ActionEval:
    action: str
    ev: float
    available: bool
    reason: str = ""
    summary: OutcomeProbs | None = None
    summary_approximate: bool = False


@dataclass
class Analysis:
    player_cards: list[Card]
    dealer_cards: list[Card]
    rules: Rules
    profile: ProbabilityProfile
    player: HandValue
    dealer: HandValue
    dealer_distribution: DealerDistribution
    actions: dict[str, ActionEval]
    recommended: str | None
    summary: OutcomeProbs | None
    immediate_bust: float
    explanation: str
    notes: list[str] = field(default_factory=list)
    dealer_natural_excluded: float = 0.0
    context: HandContext = field(default_factory=HandContext)

    @property
    def recommended_ev(self) -> float:
        if self.recommended is None:
            return 0.0
        return self.actions[self.recommended].ev

    @property
    def summary_approximate(self) -> bool:
        """Whether the displayed probability summary is an approximation.

        The SPLIT action EV includes the configured round-wide split budget and
        re-split choices, but its probability summary is a two-hand,
        no-re-split approximation.  The UI must not label that summary as exact.
        """
        if self.recommended is None:
            return False
        return self.actions[self.recommended].summary_approximate

    @property
    def available_actions(self) -> list[str]:
        return [name for name, a in self.actions.items() if a.available]

    def ev_table(self) -> list[ActionEval]:
        return [self.actions[a] for a in ACTIONS]


def _settle(
    total: int,
    natural: bool,
    dealer_probs: dict[DealerKey, float],
    payout: float,
) -> tuple[float, float, float, float]:
    """Return (ev, p_win, p_loss, p_push) for a final player total."""
    ev = win = loss = push = 0.0
    for key, prob in dealer_probs.items():
        if prob <= 0.0:
            continue
        if key == "blackjack":
            if natural:
                push += prob
            else:
                loss += prob
                ev -= prob
        elif key == "bust":
            win += prob
            ev += prob * (payout if natural else 1.0)
        else:
            if natural:
                win += prob
                ev += prob * payout
            elif total > key:
                win += prob
                ev += prob
            elif total == key:
                push += prob
            else:
                loss += prob
                ev -= prob
    return ev, win, loss, push


def _wlp_against_key(
    total_dist: dict[int, float],
    key: DealerKey,
    natural: bool,
    payout: float,
) -> tuple[float, float, float]:
    """Win/loss/push for one hand conditional on one dealer outcome."""
    win = loss = push = 0.0
    for total, prob in total_dist.items():
        if total > 21:
            loss += prob
            continue
        sub_ev, w, l, p = _settle(total, natural, {key: 1.0}, payout)
        win += w * prob
        loss += l * prob
        push += p * prob
    return win, loss, push


class EvCalculator:
    """Exact dynamic-programming EV evaluator for one table configuration."""

    def __init__(
        self,
        rules: Rules,
        profile: ProbabilityProfile,
        dealer_dist: DealerDistribution,
    ) -> None:
        self.rules = rules
        self.profile = profile
        self.dealer_dist = dealer_dist
        self._value_dist = profile.value_distribution()
        self._stand_cache: dict[tuple[int, bool], tuple[float, float, float, float]] = {}
        self._best_cache: dict[tuple[int, bool, bool, bool], float] = {}
        self._hit_cache: dict[tuple[int, bool], float] = {}
        self._total_dist_cache: dict[tuple[int, bool], dict[int, float]] = {}
        self._split_round_cache: dict[tuple[int, int], float] = {}

    # ------------------------------------------------------------------
    # Basic action values
    # ------------------------------------------------------------------
    def ev_stand(self, total: int, natural: bool = False) -> float:
        key = (total, natural)
        cached = self._stand_cache.get(key)
        if cached is None:
            cached = _settle(total, natural, self.dealer_dist.probs, self.rules.blackjack_payout)
            self._stand_cache[key] = cached
        return cached[0]

    def ev_hit(self, total: int, soft: bool) -> float:
        key = (total, soft)
        cached = self._hit_cache.get(key)
        if cached is not None:
            return cached
        ev = 0.0
        for value in range(1, 11):
            p = float(self._value_dist[value])
            if p <= 0.0:
                continue
            new_total, new_soft = add_value(total, soft, value)
            if new_total > 21:
                ev -= p
            else:
                ev += p * self._best(new_total, new_soft, can_double=False, natural=False)
        self._hit_cache[key] = ev
        return ev

    def ev_double(self, total: int, soft: bool) -> float:
        # Exactly one card, then the hand is settled; stake doubled.
        ev = 0.0
        for value in range(1, 11):
            p = float(self._value_dist[value])
            if p <= 0.0:
                continue
            new_total, _ = add_value(total, soft, value)
            if new_total > 21:
                ev -= p
            else:
                ev += p * self.ev_stand(new_total, natural=False)
        return 2.0 * ev

    def _best(
        self,
        total: int,
        soft: bool,
        can_double: bool,
        natural: bool = False,
    ) -> float:
        key = (total, soft, can_double, natural)
        cached = self._best_cache.get(key)
        if cached is not None:
            return cached
        best = max(self.ev_stand(total, natural), self.ev_hit(total, soft))
        if can_double and self.rules.double_allowed and total < 21:
            best = max(best, self.ev_double(total, soft))
        self._best_cache[key] = best
        return best

    # ------------------------------------------------------------------
    # Splitting
    # ------------------------------------------------------------------
    def _split_aces_frozen(self, value: int) -> bool:
        return value == 1 and not self.rules.hit_split_aces

    def _split_can_resplit(self, value: int) -> bool:
        if not self.rules.split_allowed:
            return False
        if self._split_aces_frozen(value):
            return False
        if value == 1 and not self.rules.resplit_aces:
            return False
        return True

    def _split_hand_after_draw(self, value: int, card_value: int) -> float:
        """Value of one split hand once its second card is known."""
        total, soft = (11, True) if value == 1 else (value, False)
        new_total, new_soft = add_value(total, soft, card_value)
        if new_total > 21:
            return -1.0
        if self._split_aces_frozen(value):
            return self.ev_stand(new_total, natural=False)
        return self._best(
            new_total,
            new_soft,
            can_double=self.rules.double_after_split,
            natural=False,
        )

    def _split_pending_ev(
        self, value: int, hands: int, splits_left: int
    ) -> float:
        """Expected total EV of pending one-card split hands.

        ``hands`` hands all start with one card of ``value`` and must draw a
        second card.  ``splits_left`` is a round-wide budget shared by every
        pending hand.  A re-split decision consumes one operation and replaces
        the current hand with two pending hands, so it is evaluated as
        ``max(continue, re-split)`` rather than unconditionally.  This makes
        the total number of split operations equal to ``max_splits`` instead of
        allowing up to ``2 ** max_splits`` terminal hands.
        """
        if hands <= 0:
            return 0.0

        hand_values = [
            self._split_hand_after_draw(value, card)
            for card in range(11)
        ]
        probabilities = self._value_dist
        mean_hand_ev = sum(
            float(probabilities[card]) * hand_values[card]
            for card in range(1, 11)
        )
        if splits_left <= 0 or not self._split_can_resplit(value):
            return hands * mean_hand_ev

        max_hands = hands + splits_left
        # q[b][n] = expected total EV of n pending hands with b splits left.
        q = [[0.0] * (max_hands + 1) for _ in range(splits_left + 1)]
        for n in range(1, max_hands + 1):
            q[0][n] = mean_hand_ev + q[0][n - 1]

        for budget in range(1, splits_left + 1):
            max_n = max_hands - budget
            for n in range(1, max_n + 1):
                continuation_future = q[budget][n - 1]
                expected = 0.0
                for card in range(1, 11):
                    p = float(probabilities[card])
                    if p <= 0.0:
                        continue
                    continuation = hand_values[card] + continuation_future
                    if card == value:
                        resplit = q[budget - 1][n + 1]
                        expected += p * max(continuation, resplit)
                    else:
                        expected += p * continuation
                q[budget][n] = expected
        return q[splits_left][hands]

    def ev_split(self, pair_value: int, splits_used: int = 0) -> float:
        """Total EV of splitting a pair, in units of the original bet.

        ``splits_used`` is the number of split operations already performed in
        this round.  The split being evaluated consumes one more operation and
        must fit within the configured round-wide ``max_splits`` limit.
        """
        if not self.rules.split_allowed or splits_used >= self.rules.max_splits:
            raise ValueError("Splitting is not available")
        key = (pair_value, splits_used)
        cached = self._split_round_cache.get(key)
        if cached is not None:
            return cached
        remaining_after_this_split = self.rules.max_splits - splits_used - 1
        result = self._split_pending_ev(
            pair_value, 2, max(0, remaining_after_this_split)
        )
        self._split_round_cache[key] = result
        return result

    # ------------------------------------------------------------------
    # Distributions used for probability display
    # ------------------------------------------------------------------
    def final_total_distribution(self, total: int, soft: bool) -> dict[int, float]:
        """Final player total distribution following optimal hit/stand play.

        Doubling is intentionally not modelled after the initial decision, so
        this describes the probabilities of the ongoing hand.
        """
        key = (total, soft)
        cached = self._total_dist_cache.get(key)
        if cached is not None:
            return cached
        if total >= 21:
            result = {total: 1.0}
            self._total_dist_cache[key] = result
            return result
        if self.ev_stand(total) >= self.ev_hit(total, soft):
            result = {total: 1.0}
            self._total_dist_cache[key] = result
            return result
        result: dict[int, float] = {}
        for value in range(1, 11):
            p = float(self._value_dist[value])
            if p <= 0.0:
                continue
            new_total, new_soft = add_value(total, soft, value)
            if new_total > 21:
                result[BUST_TOTAL] = result.get(BUST_TOTAL, 0.0) + p
            else:
                for t, prob in self.final_total_distribution(new_total, new_soft).items():
                    result[t] = result.get(t, 0.0) + p * prob
        self._total_dist_cache[key] = result
        return result

    def action_total_distribution(
        self,
        action: str,
        cards: list[Card],
        natural: bool,
    ) -> dict[int, float]:
        hv = hand_value(cards)
        if action == "STAND":
            return {hv.total: 1.0}
        if action == "DOUBLE":
            result: dict[int, float] = {}
            for value in range(1, 11):
                p = float(self._value_dist[value])
                if p <= 0.0:
                    continue
                total, _ = add_value(hv.total, hv.soft, value)
                if total > 21:
                    result[BUST_TOTAL] = result.get(BUST_TOTAL, 0.0) + p
                else:
                    result[total] = result.get(total, 0.0) + p
            return result
        if action == "HIT":
            result = {}
            for value in range(1, 11):
                p = float(self._value_dist[value])
                if p <= 0.0:
                    continue
                total, soft = add_value(hv.total, hv.soft, value)
                if total > 21:
                    result[BUST_TOTAL] = result.get(BUST_TOTAL, 0.0) + p
                else:
                    for t, prob in self.final_total_distribution(total, soft).items():
                        result[t] = result.get(t, 0.0) + p * prob
            return result
        raise ValueError(f"Unsupported action for distribution: {action}")

    def split_hand_total_distribution(self, pair_value: int) -> dict[int, float]:
        result: dict[int, float] = {}
        one_card_only = pair_value == 1 and not self.rules.hit_split_aces
        for card_value in range(1, 11):
            p = float(self._value_dist[card_value])
            if p <= 0.0:
                continue
            total, soft = add_value(11 if pair_value == 1 else pair_value,
                                    pair_value == 1, card_value)
            if total > 21:
                result[BUST_TOTAL] = result.get(BUST_TOTAL, 0.0) + p
            elif one_card_only:
                result[total] = result.get(total, 0.0) + p
            else:
                for t, prob in self.final_total_distribution(total, soft).items():
                    result[t] = result.get(t, 0.0) + p * prob
        return result


def _make_outcome_probs(
    total_dist: dict[int, float],
    dealer_probs: dict[DealerKey, float],
    natural: bool,
    payout: float,
) -> OutcomeProbs:
    win = loss = push = 0.0
    for total, prob in total_dist.items():
        if total > 21:
            loss += prob
            continue
        _, w, l, p = _settle(total, natural, dealer_probs, payout)
        win += w * prob
        loss += l * prob
        push += p * prob
    p_bust = sum(
        prob for total, prob in total_dist.items() if total > 21
    )
    return OutcomeProbs(
        p_win=win,
        p_loss=loss,
        p_push=push,
        p_bust=p_bust,
        p17=total_dist.get(17, 0.0),
        p18=total_dist.get(18, 0.0),
        p19=total_dist.get(19, 0.0),
        p20=total_dist.get(20, 0.0),
        p21=total_dist.get(21, 0.0),
        p_blackjack=1.0 if natural and total_dist.get(21, 0.0) > 0 else 0.0,
    )


def _split_outcome_probs(
    per_hand: dict[int, float],
    dealer_probs: dict[DealerKey, float],
    payout: float,
) -> OutcomeProbs:
    win = loss = push = 0.0
    for dealer_key, dealer_prob in dealer_probs.items():
        if dealer_prob <= 0.0:
            continue
        hw, hl, hp = _wlp_against_key(per_hand, dealer_key, False, payout)
        # Two independent split hands conditional on this dealer outcome.
        outcomes = {-2: hl * hl, -1: hl * hp + hp * hl, 0: hp * hp + hw * hl + hl * hw,
                    1: hw * hp + hp * hw, 2: hw * hw}
        win += dealer_prob * (outcomes[1] + outcomes[2])
        push += dealer_prob * outcomes[0]
        loss += dealer_prob * (outcomes[-1] + outcomes[-2])
    return OutcomeProbs(
        p_win=win,
        p_loss=loss,
        p_push=push,
        p_bust=per_hand.get(BUST_TOTAL, 0.0),
        p17=per_hand.get(17, 0.0),
        p18=per_hand.get(18, 0.0),
        p19=per_hand.get(19, 0.0),
        p20=per_hand.get(20, 0.0),
        p21=per_hand.get(21, 0.0),
    )


def _action_priority(action: str) -> int:
    # Tie-break towards the lower-variance action.
    return {"STAND": 0, "SURRENDER": 1, "HIT": 2, "DOUBLE": 3, "SPLIT": 4}.get(action, 9)


def dealer_hand_complete(cards: Iterable[Card], rules: Rules) -> bool:
    """Whether the entered dealer cards determine the final dealer outcome."""
    cards = list(cards)
    if not cards:
        return False
    hv = hand_value(cards)
    if hv.total > 21:
        return True
    if hv.is_blackjack:
        return True
    if hv.total >= 18:
        return True
    if hv.total == 17:
        return not (hv.soft and rules.dealer_hits_soft_17)
    return False


def settled_result(
    player_cards: Iterable[Card],
    dealer_cards: Iterable[Card],
    rules: Rules,
    bet: float = 1.0,
    *,
    from_split: bool = False,
) -> tuple[str, float] | None:
    """Deterministic result for a finished round, or ``None`` if unknown.

    Returns ``(outcome, net_profit)`` where outcome is win/loss/push.  A
    split hand reaching 21 is an ordinary 21, not a natural blackjack.
    """
    player_cards = list(player_cards)
    dealer_cards = list(dealer_cards)
    if not player_cards or not dealer_hand_complete(dealer_cards, rules):
        return None
    player = hand_value(player_cards)
    dealer = hand_value(dealer_cards)
    if player.total > 21:
        return "loss", -bet
    natural = player.is_blackjack and not from_split
    dealer_natural = dealer.is_blackjack
    if natural and dealer_natural:
        return "push", 0.0
    if dealer_natural:
        return "loss", -bet
    if natural:
        return "win", bet * rules.blackjack_payout
    if dealer.total > 21:
        return "win", bet
    if player.total > dealer.total:
        return "win", bet
    if player.total == dealer.total:
        return "push", 0.0
    return "loss", -bet


def analyze(
    player_cards: Iterable[Card],
    dealer_cards: Iterable[Card],
    rules: Rules,
    profile: ProbabilityProfile,
    *,
    context: HandContext | None = None,
) -> Analysis:
    """Full exact analysis of the current table state.

    ``context`` is only required for post-split hands.  Omitting it preserves
    the original single-hand/initial-hand behaviour.
    """
    player_cards = list(player_cards)
    dealer_cards = list(dealer_cards)
    if not player_cards:
        raise ValueError("Player has no cards")
    if not dealer_cards:
        raise ValueError("Dealer upcard is required")

    rules.validate()
    context = context or HandContext()
    player = hand_value(player_cards)
    dealer = hand_value(dealer_cards)
    raw_dealer_dist = dealer_distribution(dealer_cards, profile, rules)
    dealer_dist = raw_dealer_dist
    dealer_natural_excluded = 0.0
    peek_applied = False
    # With a peek, the player only acts after the dealer has checked for a
    # natural.  Condition the decision on that check having passed, otherwise
    # the excluded dealer-blackjack branch biases DOUBLE/SPLIT downward.
    if (
        rules.dealer_peek
        and len(dealer_cards) == 1
        and 0.0 < raw_dealer_dist.blackjack_probability < 1.0
    ):
        excluded = raw_dealer_dist.blackjack_probability
        remaining = {
            key: value
            for key, value in raw_dealer_dist.probs.items()
            if key != "blackjack"
        }
        total_prob = sum(remaining.values())
        if total_prob > 0:
            dealer_dist = DealerDistribution(
                probs={key: value / total_prob for key, value in remaining.items()},
                known_cards=list(raw_dealer_dist.known_cards),
                total=raw_dealer_dist.total,
                soft=raw_dealer_dist.soft,
            )
            dealer_natural_excluded = excluded
            peek_applied = True
    payout = rules.blackjack_payout

    notes = [
        "Independent card generation: past cards do not change future probabilities.",
        "Values are expected value in bet units; assumptions are configurable in Settings.",
    ]
    if peek_applied:
        notes.append(
            f"Dealer peek: {dealer_natural_excluded:.1%} natural-blackjack branch "
            "excluded from the action probabilities."
        )
    player_natural = player.is_blackjack and not context.from_split
    dealer_known_blackjack = (
        len(dealer_cards) == 2 and dealer.total == 21 and dealer.cards == 2
    ) or (
        rules.dealer_peek
        and len(dealer_cards) == 1
        and raw_dealer_dist.blackjack_probability >= 1.0 - 1e-12
    )

    ev = EvCalculator(rules, profile, dealer_dist)
    total = player.total
    soft = player.soft

    # Immediate bust risk for a single hit.
    immediate_bust = 0.0
    if total < 21:
        for value in range(1, 11):
            new_total, _ = add_value(total, soft, value)
            if new_total > 21:
                immediate_bust += float(ev._value_dist[value])

    pair_value = player_cards[0].value if len(player_cards) == 2 else None
    is_pair = (
        pair_value is not None and pair_value == player_cards[1].value
    )
    if context.from_split:
        resplit_allowed = (
            context.splits_used < rules.max_splits
            and not context.split_aces_locked
            and (pair_value != 1 or rules.resplit_aces)
        )
    else:
        resplit_allowed = rules.max_splits >= 1
    split_available = (
        len(player_cards) == 2
        and is_pair
        and rules.split_allowed
        and resplit_allowed
    )
    double_rule_allows = rules.double_allowed and (
        rules.double_after_split if context.from_split else True
    )
    double_available = (
        len(player_cards) == 2
        and double_rule_allows
        and total < 21
        and not player_natural
        and not context.split_aces_locked
    )
    surrender_available = (
        len(player_cards) == 2
        and rules.surrender_allowed
        and not dealer_known_blackjack
        and not context.from_split
    )

    actions: dict[str, ActionEval] = {}

    if dealer_known_blackjack:
        actions = {
            a: ActionEval(a, 0.0, False, "Dealer has blackjack") for a in ACTIONS
        }
        push = 1.0 if player_natural else 0.0
        summary = OutcomeProbs(
            p_win=0.0,
            p_loss=1.0 - push,
            p_push=push,
            p_blackjack=1.0 if player_natural else 0.0,
        )
        explanation = (
            "Dealer has a natural blackjack. The round is over: "
            + ("player blackjack pushes." if player_natural else "the player loses.")
        )
        return Analysis(
            player_cards, dealer_cards, rules, profile, player, dealer, dealer_dist,
            actions, None, summary, 0.0, explanation, notes,
            dealer_natural_excluded=dealer_natural_excluded,
            context=context,
        )

    if player.total > 21:
        actions = {a: ActionEval(a, 0.0, False, "Player hand is bust") for a in ACTIONS}
        return Analysis(
            player_cards, dealer_cards, rules, profile, player, dealer, dealer_dist,
            actions, None, OutcomeProbs(p_loss=1.0, p_bust=1.0), 0.0,
            f"Player hand is bust at {player.total}. Start a new round.", notes,
            dealer_natural_excluded=dealer_natural_excluded,
            context=context,
        )

    if context.split_aces_locked:
        actions = {
            a: ActionEval(a, 0.0, False, "Hand is locked after a split ace")
            for a in ACTIONS
        }
        summary = _make_outcome_probs(
            {total: 1.0}, dealer_dist.probs, False, payout
        )
        return Analysis(
            player_cards, dealer_cards, rules, profile, player, dealer, dealer_dist,
            actions, None, summary, 0.0,
            "Split aces receive one card only; this hand is complete.", notes,
            dealer_natural_excluded=dealer_natural_excluded,
            context=context,
        )

    # --- EV of every supported action ---------------------------------
    stand_ev = ev.ev_stand(total, player_natural)
    actions["STAND"] = ActionEval("STAND", stand_ev, True,
                                  "Hold the current total.")

    hit_ev = ev.ev_hit(total, soft)
    actions["HIT"] = ActionEval("HIT", hit_ev, total < 21,
                                "Take another card." if total < 21 else "Hand already 21.")

    if double_available:
        actions["DOUBLE"] = ActionEval(
            "DOUBLE", ev.ev_double(total, soft), True,
            "Double the bet, take exactly one card and stand.",
        )
    else:
        reason = ("Hand has more than two cards" if len(player_cards) != 2
                  else "Doubling is disabled by the configured rules")
        actions["DOUBLE"] = ActionEval("DOUBLE", 0.0, False, reason)

    if split_available:
        actions["SPLIT"] = ActionEval(
            "SPLIT",
            ev.ev_split(player_cards[0].value, context.splits_used),
            True,
            "Split the pair into two independent hands.",
        )
    else:
        if len(player_cards) != 2:
            reason = "Not a pair"
        elif not is_pair:
            reason = "Not a pair"
        elif rules.split_allowed and context.from_split:
            if context.split_aces_locked:
                reason = "Split aces are locked after one card"
            elif context.splits_used >= rules.max_splits:
                reason = "Maximum number of splits reached"
            elif pair_value == 1 and not rules.resplit_aces:
                reason = "Re-splitting aces is disabled by the configured rules"
            else:
                reason = "Splitting is disabled by the configured rules"
        else:
            reason = "Splitting is disabled by the configured rules"
        actions["SPLIT"] = ActionEval("SPLIT", 0.0, False, reason)

    if surrender_available:
        actions["SURRENDER"] = ActionEval(
            "SURRENDER", rules.surrender_ev, True,
            f"Late surrender: lose {rules.surrender_fraction:.0%} of the bet.",
        )
    else:
        actions["SURRENDER"] = ActionEval("SURRENDER", 0.0, False,
                                          "Surrender not allowed for this hand/rules")

    def action_summary(action_name: str) -> OutcomeProbs:
        if action_name == "SPLIT":
            # Display-only approximation: two hands, no later re-split.
            # The SPLIT EV above still applies the configured round-wide budget.
            per_hand = ev.split_hand_total_distribution(player_cards[0].value)
            return _split_outcome_probs(per_hand, dealer_dist.probs, payout)
        if action_name == "SURRENDER":
            return OutcomeProbs(p_loss=1.0)
        if action_name == "DOUBLE":
            dist = ev.action_total_distribution("DOUBLE", player_cards, player_natural)
            return _make_outcome_probs(dist, dealer_dist.probs, False, payout)
        if action_name == "HIT":
            dist = ev.action_total_distribution("HIT", player_cards, player_natural)
            return _make_outcome_probs(dist, dealer_dist.probs, False, payout)
        return _make_outcome_probs(
            {total: 1.0}, dealer_dist.probs, player_natural, payout
        )

    for action_name, action_eval in actions.items():
        if action_eval.available:
            action_eval.summary = action_summary(action_name)
            action_eval.summary_approximate = action_name == "SPLIT"

    available = [a for a in ACTIONS if actions[a].available]
    recommended = max(available, key=lambda a: (actions[a].ev, -_action_priority(a)))
    summary = actions[recommended].summary

    # --- Explanation ---------------------------------------------------
    alternatives = sorted(
        (a for a in available if a != recommended),
        key=lambda a: actions[a].ev,
        reverse=True,
    )
    explanation = (
        f"Recommended {recommended} on {player.label()} vs dealer "
        f"{dealer_dist.total} (upcard). EV {actions[recommended].ev:+.3f} bets."
    )
    if alternatives:
        alt = alternatives[0]
        gap = actions[recommended].ev - actions[alt].ev
        explanation += (
            f" Next best: {alt} at EV {actions[alt].ev:+.3f} "
            f"(gap {gap:+.3f})."
        )
    if recommended == "STAND" and player_natural:
        if peek_applied:
            explanation += " Dealer peek passed; the natural pays the configured payout."
        else:
            explanation += " Natural blackjack wins unless the dealer also has one."

    if player_natural:
        if peek_applied:
            notes.append(
                "Dealer peek passed: the natural pays the configured payout."
            )
        else:
            notes.append(
                "Natural blackjack pays configured payout unless dealer has blackjack."
            )
    if not rules.dealer_hits_soft_17:
        notes.append("Dealer stands on soft 17.")

    return Analysis(
        player_cards=player_cards,
        dealer_cards=dealer_cards,
        rules=rules,
        profile=profile,
        player=player,
        dealer=dealer,
        dealer_distribution=dealer_dist,
        actions=actions,
        recommended=recommended,
        summary=summary,
        immediate_bust=immediate_bust,
        explanation=explanation,
        notes=notes,
        dealer_natural_excluded=dealer_natural_excluded,
        context=context,
    )


__all__ = [
    "ACTIONS",
    "Analysis",
    "ActionEval",
    "HandContext",
    "OutcomeProbs",
    "EvCalculator",
    "analyze",
    "dealer_hand_complete",
    "settled_result",
]
