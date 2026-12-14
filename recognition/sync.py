"""Duplicate-safe synchronization between recognizer output and a hand.

A repeated capture returns the same visible cards.  The session tracks which
slots have already been applied, so only genuinely new physical cards are added.
Rank corrections update an existing slot instead of appending a duplicate.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from engine.cards import Card

from .detector import CardDetection, normalize_detected_rank


@dataclass
class SyncPlan:
    additions: list[tuple[int, str]] = field(default_factory=list)
    updates: list[tuple[int, str]] = field(default_factory=list)
    pending: list[int] = field(default_factory=list)

    @property
    def changed(self) -> bool:
        return bool(self.additions or self.updates)


class RecognitionSession:
    def __init__(self, target: str) -> None:
        self.target = target
        self.generation = -1
        self.applied: dict[int, str] = {}
        self.manual: dict[int, str] = {}
        self.last_detections: list[CardDetection] = []

    def reset(self) -> None:
        self.applied.clear()
        self.manual.clear()
        self.last_detections = []
        self.generation = -1

    def note_manual(self, slot: int, rank: str) -> None:
        normalized = normalize_detected_rank(rank)
        if normalized is not None:
            self.manual[int(slot)] = normalized

    def plan(
        self,
        detections: Iterable[CardDetection],
        existing_cards: Iterable[Card],
        *,
        generation: int = 0,
        confirm_all: bool = False,
    ) -> SyncPlan:
        if generation != self.generation:
            self.generation = generation
            self.applied.clear()
            self.manual.clear()
        existing = list(existing_cards)
        detections = sorted(list(detections), key=lambda det: det.slot)
        self.last_detections = list(detections)
        plan = SyncPlan()
        blocked = False
        for detection in detections:
            slot = int(detection.slot)
            rank = normalize_detected_rank(
                self.manual.get(slot, detection.rank)
            )
            if rank is None:
                plan.pending.append(slot)
                blocked = True
                continue
            confirmed = confirm_all or (not detection.uncertain)
            if slot < len(existing):
                current_rank = existing[slot].rank
                if current_rank != rank:
                    if confirmed:
                        plan.updates.append((slot, rank))
                        self.applied[slot] = rank
                    else:
                        plan.pending.append(slot)
                continue
            if blocked or not confirmed:
                plan.pending.append(slot)
                blocked = True
                continue
            plan.additions.append((slot, rank))
            self.applied[slot] = rank
        return plan


__all__ = ["RecognitionSession", "SyncPlan"]
