"""Localized formatting helpers shared by the UI pages.

The engine keeps English diagnostic strings.  The UI derives user-facing text
from the structured :class:`~engine.analysis.Analysis` object instead, so no
mathematical logic is duplicated and both languages stay consistent.
"""

from __future__ import annotations

from typing import Iterable

from engine.analysis import Analysis
from engine.cards import Card
from engine.hand import HandValue, hand_value
from engine.rules import Rules

from i18n import nt, t


def hand_label(hand: HandValue, *, from_split: bool = False) -> str:
    if hand.total > 21:
        return t("hand.bust", total=hand.total)
    if hand.is_blackjack and not from_split:
        return t("hand.blackjack")
    if hand.soft:
        return t("hand.soft", total=hand.total)
    return t("hand.hard", total=hand.total)


def hand_caption(
    cards: Iterable[Card], *, dealer: bool = False, from_split: bool = False
) -> str:
    cards = list(cards)
    if not cards:
        return "—"
    hand = hand_value(cards)
    if hand.is_blackjack and not from_split:
        return t("table.hand_blackjack")
    if dealer and len(cards) == 1:
        return t("table.dealer_partial", total=hand.total)
    if hand.soft:
        return f"{hand.total}{t('table.soft_suffix')}"
    return str(hand.total)


def payout_ratio(payout: float) -> str:
    known = {1.5: "3:2", 1.2: "6:5", 1.25: "5:4", 2.0: "2:1"}
    for value, label in known.items():
        if abs(payout - value) < 1e-9:
            return label
    return f"{payout:g}:1"


def rules_caption(rules: Rules) -> str:
    parts = [t("table.h17") if rules.dealer_hits_soft_17 else t("table.s17")]
    parts.append(f"BJ {payout_ratio(rules.blackjack_payout)}")
    if rules.double_after_split:
        parts.append("DAS")
    if rules.surrender_allowed:
        parts.append("LS")
    return " · ".join(parts)


def rules_description(rules: Rules) -> str:
    return t(
        "rules.description",
        s17=t("table.h17") if rules.dealer_hits_soft_17 else t("table.s17"),
        payout=f"{rules.blackjack_payout:g}",
        double=t("rules.double_on") if rules.double_allowed else t("rules.double_off"),
        das=t("rules.das") if rules.double_after_split else "",
        splits=rules.max_splits,
        surrender=t("rules.surrender") if rules.surrender_allowed else "",
        peek=t("rules.peek") if rules.dealer_peek else "",
    )


def dealer_context(count: int, *, peek_passed: bool = False) -> str:
    text = nt("table.dealer_context", count)
    if peek_passed:
        text += f" · {t('table.peek_passed')}"
    return text


def outcome_label(outcome: str) -> str:
    key = f"outcome.{outcome}"
    value = t(key)
    return value if value != key else outcome.upper()


def localized_explanation(analysis: Analysis) -> str:
    if analysis.recommended is None:
        if analysis.player.is_bust:
            return t("explanation.player_bust", total=analysis.player.total)
        if analysis.summary is not None and analysis.summary.p_push > 0.5:
            return t("explanation.dealer_blackjack")
        return t("explanation.dealer_blackjack_loss")

    action = analysis.recommended
    hand = hand_label(analysis.player, from_split=analysis.context.from_split)
    dealer_total = analysis.dealer_distribution.total
    text = t(
        "explanation.recommended",
        action=action,
        hand=hand,
        dealer=dealer_total,
        ev=analysis.recommended_ev,
    )
    alternatives = sorted(
        (
            name
            for name, result in analysis.actions.items()
            if result.available and name != action
        ),
        key=lambda name: analysis.actions[name].ev,
        reverse=True,
    )
    if alternatives:
        alt = alternatives[0]
        gap = analysis.recommended_ev - analysis.actions[alt].ev
        text += t(
            "explanation.next_best",
            action=alt,
            ev=analysis.actions[alt].ev,
            gap=gap,
        )
    if action == "STAND" and analysis.player.is_blackjack:
        text += (
            t("explanation.natural_peek")
            if analysis.dealer_natural_excluded > 0.0
            else t("explanation.natural_no_peek")
        )
    return text


def action_tooltip(analysis: Analysis | None, action: str) -> str:
    if analysis is None:
        return t("table.add_both_first")
    result = analysis.actions.get(action)
    if result is None:
        return t("table.action_disabled")
    if result.available:
        if action == "SURRENDER":
            return t(
                "action.desc.surrender",
                fraction=f"{analysis.rules.surrender_fraction:.0%}",
            )
        return t(f"action.desc.{action.lower()}")
    if analysis.recommended is None:
        if analysis.player.is_bust:
            return t("action.reason.player_bust")
        return t("action.reason.dealer_blackjack")
    if action == "DOUBLE":
        if len(analysis.player_cards) != 2:
            return t("action.reason.double_many")
        if analysis.rules.double_allowed and analysis.context.from_split and not analysis.rules.double_after_split:
            return t("action.reason.double_das")
        return t("action.reason.double_disabled")
    if action == "SPLIT":
        if len(analysis.player_cards) != 2:
            return t("action.reason.split_not_pair")
        if analysis.context.from_split:
            if analysis.context.split_aces_locked:
                return t("action.reason.split_aces_locked")
            if analysis.context.splits_used >= analysis.rules.max_splits:
                return t("action.reason.split_limit")
            if analysis.player_cards[0].value == 1 and not analysis.rules.resplit_aces:
                return t("action.reason.resplit_aces")
        return t("action.reason.split_disabled")
    if action == "SURRENDER":
        return t("action.reason.surrender_disabled")
    if action == "HIT":
        return t("action.reason.hit_21")
    return t("table.action_disabled")


def localized_sim_note(note: str) -> str:
    if note.startswith("Deterministic surrender"):
        return t("mc.note_surrender")
    if "Split simulation" in note:
        text = t("mc.note_independent")
        if "does not re-split" in note:
            text += " " + t("mc.note_split")
        return text
    if note.startswith("Independent draws"):
        return t("mc.note_independent")
    return note


__all__ = [
    "action_tooltip",
    "dealer_context",
    "hand_caption",
    "hand_label",
    "localized_explanation",
    "localized_sim_note",
    "outcome_label",
    "payout_ratio",
    "rules_caption",
    "rules_description",
]
