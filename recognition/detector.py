"""Local card detection and rank recognition with OpenCV + NumPy.

The recognizer only looks at pixels inside the user-selected region.  It never
reads game memory, injects code or controls the game.  Recognition is
deliberately conservative: low confidence and ambiguous matches are marked as
uncertain so the user can confirm or correct them.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Iterable
import sys

import numpy as np

try:  # pragma: no cover - import depends on the installed extras
    import cv2
except Exception:  # pragma: no cover
    cv2 = None  # type: ignore[assignment]

from engine.cards import normalize_rank


class OpenCVUnavailable(RuntimeError):
    pass


@dataclass(slots=True)
class CardDetection:
    slot: int
    bbox: tuple[int, int, int, int]
    rank: str | None
    confidence: float
    margin: float
    uncertain: bool
    suit: str | None = None
    suit_confidence: float = 0.0

    @property
    def confidence_percent(self) -> float:
        return round(self.confidence * 100.0, 1)


@dataclass(frozen=True)
class _Candidate:
    bbox: tuple[int, int, int, int]

    @property
    def area(self) -> int:
        return self.bbox[2] * self.bbox[3]

    def iou(self, other: "_Candidate") -> float:
        ax, ay, aw, ah = self.bbox
        bx, by, bw, bh = other.bbox
        left = max(ax, bx)
        top = max(ay, by)
        right = min(ax + aw, bx + bw)
        bottom = min(ay + ah, by + bh)
        if right <= left or bottom <= top:
            return 0.0
        intersection = (right - left) * (bottom - top)
        union = self.area + other.area - intersection
        return intersection / union if union else 0.0


GLYPH_SIZE = (48, 64)


def _require_cv2():
    if cv2 is None:
        raise OpenCVUnavailable("OpenCV is not installed")
    return cv2


def _read_gray_image(path: Path) -> np.ndarray | None:
    """Read a grayscale image through Python I/O rather than cv2.imread.

    OpenCV's Windows file path handling cannot reliably open files below a
    non-ASCII directory.  Reading the bytes with pathlib and decoding the
    in-memory buffer keeps the recognizer working from Cyrillic and other
    Unicode installation or workspace paths.
    """
    cv2 = _require_cv2()
    try:
        payload = path.read_bytes()
    except OSError:
        return None
    if not payload:
        return None
    buffer = np.frombuffer(payload, dtype=np.uint8)
    try:
        return cv2.imdecode(buffer, cv2.IMREAD_GRAYSCALE)
    except cv2.error:  # pragma: no cover - damaged image data
        return None


def _fit_glyph(glyph: np.ndarray) -> np.ndarray:
    cv2 = _require_cv2()
    target_w, target_h = GLYPH_SIZE
    h, w = glyph.shape[:2]
    if h <= 0 or w <= 0:
        return np.zeros((target_h, target_w), dtype=np.uint8)
    scale = min((target_w - 4) / w, (target_h - 4) / h)
    size = (max(1, int(round(w * scale))), max(1, int(round(h * scale))))
    resized = cv2.resize(glyph, size, interpolation=cv2.INTER_AREA)
    canvas = np.zeros((target_h, target_w), dtype=np.uint8)
    x = (target_w - size[0]) // 2
    y = (target_h - size[1]) // 2
    canvas[y : y + size[1], x : x + size[0]] = resized
    return canvas


def _rank_asset_dir() -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / "assets" / "cards" / "ranks"


@lru_cache(maxsize=1)
def rank_templates() -> dict[str, list[np.ndarray]]:
    """Synthetic font glyphs plus references from the bundled card deck."""
    cv2 = _require_cv2()
    fonts = (
        cv2.FONT_HERSHEY_SIMPLEX,
        cv2.FONT_HERSHEY_DUPLEX,
        cv2.FONT_HERSHEY_TRIPLEX,
        cv2.FONT_HERSHEY_COMPLEX,
    )
    templates: dict[str, list[np.ndarray]] = {}
    for rank in ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"):
        variants: list[np.ndarray] = []
        for font in fonts:
            for scale in (1.1, 1.5, 1.9):
                for thickness in (1, 2, 3):
                    canvas = np.zeros((140, 140), dtype=np.uint8)
                    (text_w, text_h), baseline = cv2.getTextSize(
                        rank, font, scale, thickness
                    )
                    while text_w > 126 and scale > 0.4:
                        scale *= 0.9
                        (text_w, text_h), baseline = cv2.getTextSize(
                            rank, font, scale, thickness
                        )
                    org = (
                        max(2, (140 - text_w) // 2),
                        max(text_h + 2, (140 + text_h) // 2),
                    )
                    cv2.putText(
                        canvas,
                        rank,
                        org,
                        font,
                        scale,
                        255,
                        thickness,
                        cv2.LINE_AA,
                    )
                    ys, xs = np.nonzero(canvas)
                    if len(xs) == 0:
                        continue
                    crop = canvas[
                        ys.min() : ys.max() + 1, xs.min() : xs.max() + 1
                    ]
                    variants.append(_fit_glyph(crop))
        # A tiny reference captured from the shipped deck keeps the recognizer
        # consistent with the traditional serif faces the application draws.
        reference = _read_gray_image(_rank_asset_dir() / f"{rank}.png")
        if reference is not None:
            variants.append(_fit_glyph(reference))
        templates[rank] = variants
    return templates


def _split_overlapping_row(
    image: np.ndarray, x: int, y: int, w: int, h: int
) -> list[_Candidate]:
    """Split a merged bright contour into individual overlapping cards.

    Face-up cards in a hand usually overlap horizontally.  Their white areas
    merge into one wide contour, but the printed card edges still produce
    vertical lines.  Use those lines (plus the contour bounds) as card starts.
    """
    cv2 = _require_cv2()
    card_w = max(18, int(round(h * 0.714)))
    if w < card_w * 1.25:
        return [_Candidate((x, y, w, h))]
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 30, 90)
    lines = cv2.HoughLinesP(
        edges,
        1,
        np.pi / 180,
        threshold=max(24, int(h * 0.35)),
        minLineLength=max(30, int(h * 0.55)),
        maxLineGap=8,
    )
    starts = {x, max(x, x + w - card_w)}
    if lines is not None:
        for line in lines[:, 0]:
            x1, y1, x2, y2 = (int(v) for v in line)
            if abs(x2 - x1) > 2:
                continue
            if y2 < y or y1 > y + h:
                continue
            if abs(y2 - y1) < h * 0.55:
                continue
            line_x = (x1 + x2) // 2
            if x - 2 <= line_x <= x + w - card_w + 2:
                starts.add(line_x)
    ordered: list[int] = []
    for value in sorted(starts):
        if not ordered or value - ordered[-1] > max(6, int(h * 0.06)):
            ordered.append(value)
    boxes: list[_Candidate] = []
    for left in ordered:
        width = min(card_w, x + w - left)
        if width >= card_w * 0.72:
            boxes.append(_Candidate((left, y, width, h)))
    return boxes or [_Candidate((x, y, w, h))]


def _detect_boxes(image: np.ndarray) -> list[_Candidate]:
    """Find bright, card-shaped regions (face-up cards)."""
    cv2 = _require_cv2()
    height, width = image.shape[:2]
    if height < 20 or width < 20:
        return []
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    masks = [
        cv2.inRange(hsv, (0, 0, 125), (180, 85, 255)),
        cv2.inRange(hsv, (0, 0, 160), (180, 155, 255)),
    ]
    candidates: list[_Candidate] = []
    for mask in masks:
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        mask = cv2.morphologyEx(
            mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        )
        contours, _ = cv2.findContours(
            mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        image_area = float(height * width)
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            if w < 18 or h < 26:
                continue
            if w * h < image_area * 0.004 or w * h > image_area * 0.92:
                continue
            aspect = w / float(h)
            contour_area = float(cv2.contourArea(contour))
            fill = contour_area / float(w * h) if w * h else 0.0
            if fill < 0.52:
                continue
            if aspect > 1.15:
                candidates.extend(_split_overlapping_row(image, x, y, w, h))
                continue
            if not 0.40 <= aspect <= 1.15:
                continue
            candidates.append(_Candidate((x, y, w, h)))
    # Prefer larger boxes and remove nested/duplicate detections.
    candidates.sort(key=lambda c: c.area, reverse=True)
    kept: list[_Candidate] = []
    for candidate in candidates:
        if any(candidate.iou(other) > 0.35 for other in kept):
            continue
        kept.append(candidate)
    kept.sort(key=lambda c: (c.bbox[0], c.bbox[1]))
    return kept


def _extract_glyph(card: np.ndarray) -> np.ndarray | None:
    """Extract the rank index from the top-left corner of a card."""
    cv2 = _require_cv2()
    h, w = card.shape[:2]
    if h < 20 or w < 16:
        return None
    x0 = int(w * 0.035)
    x1 = max(x0 + 8, int(w * 0.55))
    y0 = int(h * 0.025)
    y1 = max(y0 + 10, int(h * 0.46))
    crop = card[y0:y1, x0:x1]
    if crop.size == 0:
        return None
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    scale = max(1.0, 110.0 / max(1, gray.shape[0]))
    if scale > 1.01:
        gray = cv2.resize(
            gray,
            None,
            fx=scale,
            fy=scale,
            interpolation=cv2.INTER_CUBIC,
        )
    gray = cv2.GaussianBlur(gray, (3, 3), 0)
    best: np.ndarray | None = None
    best_score = -1.0
    area = float(gray.shape[0] * gray.shape[1])
    for flag in (cv2.THRESH_BINARY_INV, cv2.THRESH_BINARY):
        _, binary = cv2.threshold(gray, 0, 255, flag | cv2.THRESH_OTSU)
        ink_fraction = float(np.count_nonzero(binary)) / area if area else 0.0
        if not 0.012 <= ink_fraction <= 0.60:
            continue
        # Remove the card border from consideration.
        border = max(1, int(min(gray.shape) * 0.02))
        if border * 2 < min(gray.shape):
            binary[:border, :] = 0
            binary[-border:, :] = 0
            binary[:, :border] = 0
            binary[:, -border:] = 0
        count, labels, stats, _ = cv2.connectedComponentsWithStats(binary, 8)
        boxes: list[tuple[int, int, int, int]] = []
        crop_h = gray.shape[0]
        for index in range(1, count):
            bx, by, bw, bh, comp_area = stats[index]
            if comp_area < max(4, int(area * 0.0015)):
                continue
            # The suit symbol sits below the rank; ignore the lower part.
            if by > crop_h * 0.72:
                continue
            boxes.append((int(bx), int(by), int(bw), int(bh)))
        if not boxes:
            continue
        # The suit symbol sits below the rank.  Keep only components that share
        # the vertical band of the topmost glyph so the index is not polluted by
        # the suit pip.
        top_box = min(boxes, key=lambda b: (b[1], -b[3]))
        band_bottom = top_box[1] + max(6, int(top_box[3] * 1.05))
        rank_boxes = [b for b in boxes if b[1] <= band_bottom]
        if not rank_boxes:
            rank_boxes = boxes
        left = min(b[0] for b in rank_boxes)
        top = min(b[1] for b in rank_boxes)
        right = max(b[0] + b[2] for b in rank_boxes)
        bottom = max(b[1] + b[3] for b in rank_boxes)
        pad = 2
        left = max(0, left - pad)
        top = max(0, top - pad)
        right = min(binary.shape[1], right + pad)
        bottom = min(binary.shape[0], bottom + pad)
        glyph = binary[top:bottom, left:right]
        if glyph.size == 0:
            continue
        # Prefer the polarity with a compact, glyph-like ink footprint.
        footprint = float(np.count_nonzero(glyph)) / glyph.size
        score = 1.0 - abs(footprint - 0.28)
        if score > best_score:
            best_score = score
            best = glyph
    return _fit_glyph(best) if best is not None else None


def _match_rank(glyph: np.ndarray) -> tuple[str | None, float, float]:
    cv2 = _require_cv2()
    scores: list[tuple[float, str]] = []
    for rank, variants in rank_templates().items():
        values: list[float] = []
        for template in variants:
            try:
                value = float(
                    cv2.matchTemplate(
                        glyph, template, cv2.TM_CCOEFF_NORMED
                    )[0, 0]
                )
            except cv2.error:  # pragma: no cover - defensive
                continue
            if np.isfinite(value):
                values.append(value)
        if not values:
            continue
        values.sort(reverse=True)
        top = values[:2]
        scores.append((sum(top) / len(top), rank))
    if not scores:
        return None, 0.0, 0.0
    scores.sort(reverse=True)
    best_score, best_rank = scores[0]
    second = scores[1][0] if len(scores) > 1 else 0.0
    confidence = max(0.0, min(1.0, (best_score - 0.08) / 0.84))
    margin = best_score - second
    return best_rank, confidence, margin


def _suit_asset_dir() -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / "assets" / "cards" / "suits"


@lru_cache(maxsize=1)
def suit_templates() -> dict[str, list[np.ndarray]]:
    """Shape references for the four suits at several raster scales."""
    cv2 = _require_cv2()
    templates: dict[str, list[np.ndarray]] = {
        "spades": [],
        "hearts": [],
        "diamonds": [],
        "clubs": [],
    }
    bundle = _suit_asset_dir() / "templates.npz"
    if bundle.exists():
        try:
            with np.load(bundle) as data:
                for key in data.files:
                    suit = key.split("_", 1)[0]
                    if suit in templates:
                        templates[suit].append(np.asarray(data[key], dtype=np.uint8))
        except (OSError, ValueError):  # pragma: no cover - damaged asset
            pass
    for suit in templates:
        path = _suit_asset_dir() / f"{suit}.png"
        if not path.exists():
            continue
        image = _read_gray_image(path)
        if image is None:
            continue
        _, binary = cv2.threshold(image, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
        ys, xs = np.nonzero(binary)
        if len(xs) == 0:
            continue
        crop = binary[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
        templates[suit].append(_fit_glyph(crop))
    return templates


def _extract_suit(card: np.ndarray) -> tuple[np.ndarray | None, bool | None]:
    """Return a normalized corner suit mask and whether it is red."""
    cv2 = _require_cv2()
    h, w = card.shape[:2]
    if h < 24 or w < 18:
        return None, None
    # The corner index lives under the rank.  Include the rank so the suit can
    # be found relative to it, but stop before the central deck graphic.
    x0 = int(w * 0.035)
    x1 = max(x0 + 10, int(w * 0.275))
    y0 = int(h * 0.025)
    y1 = max(y0 + 16, int(h * 0.56))
    crop = card[y0:y1, x0:x1]
    if crop.size == 0:
        return None, None
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    red = cv2.inRange(hsv, (0, 70, 30), (14, 255, 255))
    red |= cv2.inRange(hsv, (164, 70, 30), (180, 255, 255))
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    dark = cv2.inRange(gray, 0, 105)
    ink = cv2.bitwise_or(red, dark)
    ink = cv2.morphologyEx(
        ink, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    )
    count, labels, stats, _ = cv2.connectedComponentsWithStats(ink, 8)
    area = float(crop.shape[0] * crop.shape[1])
    boxes: list[tuple[int, int, int, int, int]] = []
    for index in range(1, count):
        bx, by, bw, bh, comp_area = stats[index]
        if comp_area < max(8, int(area * 0.003)):
            continue
        if bw < 4 or bh < 4:
            continue
        boxes.append((int(bx), int(by), int(bw), int(bh), index))
    if not boxes:
        return None, None
    top = min(box[1] for box in boxes)
    rank_band = max(5, int(crop.shape[0] * 0.05))
    rank_boxes = [box for box in boxes if box[1] <= top + rank_band]
    rank_bottom = max(box[1] + box[3] for box in rank_boxes)
    suit_boxes = [
        box
        for box in boxes
        if box[1] >= rank_bottom - 2 and box[1] <= rank_bottom + crop.shape[0] * 0.20
    ]
    if not suit_boxes:
        suit_boxes = [box for box in boxes if box[1] > top + rank_band]
    if not suit_boxes:
        return None, None
    selected = np.zeros_like(ink)
    for _bx, _by, _bw, _bh, index in suit_boxes:
        selected[labels == index] = 255
    ys, xs = np.nonzero(selected)
    if len(xs) == 0:
        return None, None
    glyph = selected[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    red_fraction = float(np.count_nonzero(red[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1])) / max(
        1.0, float(np.count_nonzero(glyph))
    )
    # Gold filigree is not a suit; if the glyph is mostly neutral it is black.
    is_red = red_fraction >= 0.25
    return _fit_glyph(glyph), is_red


def _match_suit(mask: np.ndarray, is_red: bool) -> tuple[str | None, float, float]:
    cv2 = _require_cv2()
    templates = suit_templates()
    candidates = ("hearts", "diamonds") if is_red else ("spades", "clubs")
    scores: list[tuple[float, str]] = []
    for suit in candidates:
        variants = templates.get(suit, [])
        values: list[float] = []
        for template in variants:
            try:
                value = float(cv2.matchTemplate(mask, template, cv2.TM_CCOEFF_NORMED)[0, 0])
            except cv2.error:  # pragma: no cover - defensive
                continue
            if np.isfinite(value):
                values.append(value)
        if values:
            values.sort(reverse=True)
            scores.append((sum(values[:2]) / min(2, len(values)), suit))
    if not scores:
        return None, 0.0, 0.0
    scores.sort(reverse=True)
    best_score, best_suit = scores[0]
    second = scores[1][0] if len(scores) > 1 else 0.0
    confidence = max(0.0, min(1.0, (best_score - 0.18) / 0.72))
    margin = best_score - second
    return best_suit, confidence, margin


class CardRecognizer:
    """Detect visible cards and recognize their ranks inside a screen region."""

    def __init__(
        self,
        *,
        min_confidence: float = 0.55,
        min_margin: float = 0.035,
        max_cards: int = 12,
    ) -> None:
        self.min_confidence = float(min_confidence)
        self.min_margin = float(min_margin)
        self.max_cards = int(max_cards)

    def recognize(
        self, image: np.ndarray, *, threshold: float | None = None
    ) -> list[CardDetection]:
        if cv2 is None:
            raise OpenCVUnavailable("OpenCV is not installed")
        if image is None or getattr(image, "size", 0) == 0:
            return []
        if image.ndim == 2:
            image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        elif image.shape[2] == 4:
            image = image[:, :, :3]
        threshold = self.min_confidence if threshold is None else float(threshold)
        detections: list[CardDetection] = []
        boxes = _detect_boxes(image)[: self.max_cards]
        for slot, candidate in enumerate(boxes):
            x, y, w, h = candidate.bbox
            card = image[y : y + h, x : x + w]
            source_width = w
            # Normalize card scale so corner glyphs have enough pixels at every
            # resolution and the reference templates stay comparable.
            if card.shape[0] < 260 or card.shape[1] < 170:
                card = cv2.resize(card, (300, 420), interpolation=cv2.INTER_CUBIC)
            elif card.shape[0] > 500 or card.shape[1] > 360:
                card = cv2.resize(card, (300, 420), interpolation=cv2.INTER_AREA)
            glyph = _extract_glyph(card)
            if source_width < 110:
                suit_mask, is_red = _extract_suit(card)
                # At extremely small capture sizes the corner pip is only a few
                # pixels wide; report an unknown suit instead of guessing.
                suit_mask = None
            else:
                suit_mask, is_red = _extract_suit(card)
            suit = None
            suit_confidence = 0.0
            if suit_mask is not None and is_red is not None:
                suit, suit_confidence, _suit_margin = _match_suit(suit_mask, is_red)
                if suit_confidence < 0.30:
                    suit = None
            if glyph is None:
                detections.append(
                    CardDetection(slot, candidate.bbox, None, 0.0, 0.0, True, suit, suit_confidence)
                )
                continue
            rank, confidence, margin = _match_rank(glyph)
            uncertain = (
                rank is None
                or confidence < threshold
                or margin < self.min_margin
            )
            detections.append(
                CardDetection(
                    slot=slot,
                    bbox=candidate.bbox,
                    rank=rank,
                    confidence=confidence,
                    margin=margin,
                    uncertain=uncertain,
                    suit=suit,
                    suit_confidence=suit_confidence,
                )
            )
        return detections


def normalize_detected_rank(rank: str | None) -> str | None:
    if rank is None:
        return None
    try:
        return normalize_rank(rank)
    except ValueError:
        return None


def candidate_boxes(image: np.ndarray) -> Iterable[tuple[int, int, int, int]]:
    """Expose detected boxes for diagnostics and tests."""
    return [candidate.bbox for candidate in _detect_boxes(image)]


__all__ = [
    "CardDetection",
    "CardRecognizer",
    "OpenCVUnavailable",
    "candidate_boxes",
    "normalize_detected_rank",
    "rank_templates",
]
