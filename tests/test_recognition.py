"""Stage 2 tests: local card detection, confidence, sync and manual fixes."""

from __future__ import annotations

import numpy as np
import pytest

from engine.cards import Card
from recognition.detector import (
    CardDetection,
    CardRecognizer,
    candidate_boxes,
    normalize_detected_rank,
)
from recognition.regions import CaptureRegion
from recognition.sync import RecognitionSession

cv2 = pytest.importorskip("cv2")

RANKS = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")


def _card(rank: str | None, width: int = 120, height: int = 168) -> np.ndarray:
    image = np.full((height, width, 3), (248, 248, 248), dtype=np.uint8)
    cv2.rectangle(image, (0, 0), (width - 1, height - 1), (40, 40, 40), 2)
    if rank:
        scale = 1.2 if len(rank) == 1 else 0.9
        cv2.putText(
            image,
            rank,
            (int(width * 0.07), int(height * 0.21)),
            cv2.FONT_HERSHEY_DUPLEX,
            scale,
            (20, 20, 20),
            2,
            cv2.LINE_AA,
        )
        cv2.circle(
            image,
            (int(width * 0.16), int(height * 0.28)),
            5,
            (20, 20, 20),
            -1,
        )
    return image


def _scene(ranks: list[str | None]) -> np.ndarray:
    width = len(ranks) * 160 + 20
    image = np.full((240, width, 3), (30, 90, 45), dtype=np.uint8)
    for index, rank in enumerate(ranks):
        x = 20 + index * 150
        image[30 : 30 + 168, x : x + 120] = _card(rank)
    return image


@pytest.mark.parametrize("rank", RANKS)
def test_every_rank_is_recognized(rank: str) -> None:
    detections = CardRecognizer().recognize(_scene([rank]))
    assert len(detections) == 1
    detection = detections[0]
    assert detection.rank == rank
    assert detection.uncertain is False
    assert detection.confidence >= 0.55
    assert detection.margin > 0.03


def test_multiple_cards_are_sorted_and_confident() -> None:
    detections = CardRecognizer().recognize(_scene(["A", "10", "K"]))
    assert [d.slot for d in detections] == [0, 1, 2]
    assert [d.rank for d in detections] == ["A", "10", "K"]
    assert all(not d.uncertain for d in detections)


def test_candidate_boxes_finds_each_card() -> None:
    boxes = list(candidate_boxes(_scene(["A", "10", "K"])))
    assert len(boxes) == 3
    assert boxes == sorted(boxes, key=lambda box: (box[0], box[1]))


def test_blank_card_is_uncertain_and_can_be_corrected() -> None:
    detections = CardRecognizer().recognize(_scene([None]))
    assert len(detections) == 1
    assert detections[0].rank is None
    assert detections[0].uncertain is True
    assert detections[0].confidence == 0.0


def test_low_margin_marks_detection_as_uncertain() -> None:
    detections = CardRecognizer(min_margin=0.20).recognize(_scene(["8"]))
    assert len(detections) == 1
    assert detections[0].rank == "8"
    assert detections[0].uncertain is True


def test_confidence_threshold_accepts_clear_detection() -> None:
    detections = CardRecognizer(min_confidence=0.60).recognize(_scene(["8"]))
    assert len(detections) == 1
    assert detections[0].confidence >= 0.60
    assert detections[0].uncertain is False


def test_normalize_rank_accepts_ten_alias() -> None:
    assert normalize_detected_rank("T") == "10"
    assert normalize_detected_rank("a") == "A"
    assert normalize_detected_rank(None) is None
    assert normalize_detected_rank("?") is None


def test_region_roundtrip_and_mss_mapping() -> None:
    region = CaptureRegion(left=-100, top=40, width=300, height=160)
    assert CaptureRegion.from_dict(region.to_dict()) == region
    assert region.as_mss() == {"left": -100, "top": 40, "width": 300, "height": 160}
    assert CaptureRegion.from_dict(None) is None
    assert CaptureRegion.from_dict({"left": 0, "width": 0}) is None


def test_repeated_captures_do_not_duplicate_cards() -> None:
    session = RecognitionSession("player")
    detections = CardRecognizer().recognize(_scene(["10", "6"]))
    first = session.plan(detections, [], generation=0)
    assert first.additions == [(0, "10"), (1, "6")]
    cards = [Card("10"), Card("6")]
    second = session.plan(detections, cards, generation=0)
    assert second.additions == []
    assert second.updates == []
    assert second.pending == []


def test_second_card_of_same_rank_is_allowed() -> None:
    session = RecognitionSession("player")
    detections = CardRecognizer().recognize(_scene(["10", "10"]))
    plan = session.plan(detections, [], generation=0)
    assert plan.additions == [(0, "10"), (1, "10")]


def test_manual_correction_updates_existing_card() -> None:
    session = RecognitionSession("player")
    detections = [
        CardDetection(0, (0, 0, 100, 140), "A", 0.9, 0.2, False),
    ]
    session.plan(detections, [], generation=0)
    session.note_manual(0, "K")
    plan = session.plan(detections, [Card("A")], generation=0)
    assert plan.updates == [(0, "K")]
    assert plan.additions == []


def test_uncertain_card_blocks_later_additions_until_confirmed() -> None:
    session = RecognitionSession("player")
    detections = [
        CardDetection(0, (0, 0, 100, 140), "10", 1.0, 0.4, False),
        CardDetection(1, (110, 0, 100, 140), None, 0.0, 0.0, True),
        CardDetection(2, (220, 0, 100, 140), "5", 1.0, 0.4, False),
    ]
    plan = session.plan(detections, [], generation=0)
    assert plan.additions == [(0, "10")]
    assert sorted(plan.pending) == [1, 2]
    session.note_manual(1, "4")
    confirmed = session.plan(detections, [Card("10")], generation=0, confirm_all=True)
    assert confirmed.additions == [(1, "4"), (2, "5")]


def test_generation_change_resets_recognition_session() -> None:
    session = RecognitionSession("player")
    detections = [CardDetection(0, (0, 0, 100, 140), "10", 1.0, 0.4, False)]
    session.plan(detections, [Card("10")], generation=0)
    plan = session.plan(detections, [Card("10")], generation=1)
    assert plan.additions == []
    assert session.applied == {}


def test_capture_region_rejects_invalid() -> None:
    with pytest.raises(ValueError):
        CaptureRegion(0, 0, 0, 100)
    with pytest.raises(ValueError):
        CaptureRegion(0, 0, 100, 0)
