"""Stage 3: offline Test Recognition workflow and 52-card synthetic coverage."""

from __future__ import annotations

import os
import shutil

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtCore import QRectF
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from config.settings import AppSettings, SettingsStore
from i18n import set_language, t
from recognition import detector
from recognition.detector import CardDetection, CardRecognizer
from ui.offline_test_page import EXAMPLE_PATH, OfflineTestPage
from ui.state import GameState

ROOT = EXAMPLE_PATH.parents[2]
RANKS = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")
SUITS = ("spades", "hearts", "diamonds", "clubs")


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app
    app.processEvents()


@pytest.fixture
def page(qapp, tmp_path):
    set_language("ru")
    settings = AppSettings()
    state = GameState(settings)
    widget = OfflineTestPage(state, settings)
    yield widget, state, settings
    widget.deleteLater()
    set_language("ru")


def _card_image(suit: str, rank: str, width: int = 150, height: int = 210) -> np.ndarray:
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(0)
    painter = QPainter(image)
    QSvgRenderer(str(ROOT / "assets" / "cards" / f"{suit}_{rank}.svg")).render(painter)
    painter.end()
    converted = image.convertToFormat(QImage.Format.Format_BGR888)
    buffer = np.frombuffer(converted.bits(), dtype=np.uint8).reshape(
        converted.height(), converted.bytesPerLine()
    )
    return buffer[:, : converted.width() * 3].reshape(
        converted.height(), converted.width(), 3
    ).copy()


def _scene(cards, *, step: int = 160, card_size=(150, 210)) -> np.ndarray:
    width, height = card_size
    canvas_width = 20 + step * (len(cards) - 1) + width + 20
    image = np.full((height + 40, canvas_width, 3), (30, 90, 45), dtype=np.uint8)
    for index, (suit, rank) in enumerate(cards):
        card = _card_image(suit, rank, width, height)
        x = 20 + index * step
        image[20 : 20 + height, x : x + width] = card
    return image


def test_all_52_bundled_card_identities_are_recognized() -> None:
    recognizer = CardRecognizer(max_cards=30)
    for suit in SUITS:
        cards = [(suit, rank) for rank in RANKS]
        detections = recognizer.recognize(_scene(cards))
        assert [d.rank for d in detections] == list(RANKS), suit
        assert [d.suit for d in detections] == [suit] * len(RANKS), suit
        assert all(d.confidence >= 0.55 for d in detections)


def test_all_52_card_identities_are_recognized_from_cyrillic_asset_path(
    tmp_path, monkeypatch
) -> None:
    asset_root = tmp_path / "кириллица" / "активы" / "карты"
    shutil.copytree(ROOT / "assets" / "cards", asset_root)
    assert not str(asset_root).isascii()
    monkeypatch.setattr(detector, "_rank_asset_dir", lambda: asset_root / "ranks")
    monkeypatch.setattr(detector, "_suit_asset_dir", lambda: asset_root / "suits")
    detector.rank_templates.cache_clear()
    detector.suit_templates.cache_clear()
    try:
        recognizer = CardRecognizer(max_cards=30)
        for suit in SUITS:
            detections = recognizer.recognize(
                _scene([(suit, rank) for rank in RANKS])
            )
            assert [d.rank for d in detections] == list(RANKS), suit
            assert [d.suit for d in detections] == [suit] * len(RANKS), suit
            assert all(d.confidence >= 0.55 for d in detections), suit
    finally:
        detector.rank_templates.cache_clear()
        detector.suit_templates.cache_clear()


@pytest.mark.parametrize("factor", (0.8, 1.0, 1.2))
def test_scale_and_resolution_changes(factor: float) -> None:
    width = int(150 * factor)
    height = int(210 * factor)
    detections = CardRecognizer().recognize(
        _scene([("spades", "A"), ("hearts", "10"), ("clubs", "7")], step=int(165 * factor),
               card_size=(width, height))
    )
    assert [(d.rank, d.suit) for d in detections] == [
        ("A", "spades"), ("10", "hearts"), ("7", "clubs")
    ]


def test_partially_overlapping_cards_are_split_and_recognized() -> None:
    scene = _scene(
        [("spades", "A"), ("hearts", "K"), ("clubs", "7")],
        step=105,
    )
    detections = CardRecognizer().recognize(scene)
    assert [(d.rank, d.suit) for d in detections] == [
        ("A", "spades"), ("K", "hearts"), ("7", "clubs")
    ]


def test_uncertain_detection_requires_manual_confirmation(page) -> None:
    widget, state, _settings = page
    set_language("en")
    widget._load_example()
    widget.detections["player"] = [
        CardDetection(0, (0, 0, 150, 210), None, 0.0, 0.0, True)
    ]
    widget._refresh_all()
    assert "Needs confirmation" in widget.tables["player"].item(0, 4).text()
    assert widget.send_button.isEnabled()


def test_manual_rank_and_suit_correction(page) -> None:
    widget, state, _settings = page
    set_language("en")
    widget.retranslate()
    widget._load_example()
    widget._detect()
    detection = widget.detections["player"][0]
    combo = widget._combos["player"][detection.slot]
    combo.setCurrentIndex(combo.findData("K"))
    suit_combo = widget._suit_combos["player"][detection.slot]
    suit_combo.setCurrentIndex(suit_combo.findData("hearts"))
    assert widget.detections["player"][0].rank == "K"
    assert widget.detections["player"][0].suit == "hearts"
    assert widget.detections["player"][0].confidence == 1.0
    assert "Ready" in widget.tables["player"].item(0, 4).text()


def test_repeated_detection_does_not_duplicate(page) -> None:
    widget, _state, _settings = page
    widget._load_example()
    widget._detect()
    first = [len(value) for value in widget.detections.values()]
    widget._detect()
    assert [len(value) for value in widget.detections.values()] == first
    assert [(d.rank, d.suit) for d in widget.detections["player"]] == [
        ("A", "spades"), ("9", "hearts")
    ]


def test_offline_test_marks_split_probability_summary_approximate(page):
    widget, _state, _settings = page
    widget.detections["player"] = [
        CardDetection(0, (0, 0, 150, 210), "8", 1.0, 0.5, False, "spades", 1.0),
        CardDetection(1, (160, 0, 150, 210), "8", 1.0, 0.5, False, "hearts", 1.0),
    ]
    widget.detections["dealer"] = [
        CardDetection(0, (0, 0, 150, 210), "6", 1.0, 0.5, False, "clubs", 1.0),
    ]
    widget._refresh_all()
    text = widget.final_label.text()
    assert "≈ " in text
    assert t("table.split_probability_approx") in text


def test_import_png_and_jpeg(page, tmp_path, qapp, monkeypatch) -> None:
    widget, _state, _settings = page
    source = QImage(str(EXAMPLE_PATH))
    assert not source.isNull()
    for suffix in (".png", ".jpg", ".jpeg"):
        path = tmp_path / f"table{suffix}"
        assert source.save(str(path))
        monkeypatch.setattr(
            QFileDialog, "getOpenFileName",
            staticmethod(lambda *args, p=path, **kwargs: (str(p), "")),
        )
        widget._import_image()
        assert widget.image is not None
        assert widget.image_path == path


def test_saved_test_regions_roundtrip(page, tmp_path) -> None:
    widget, _state, settings = page
    widget._load_example()
    widget._save_regions()
    store = SettingsStore(tmp_path / "settings.json")
    store.save(settings)
    loaded = store.load()
    assert loaded.test_player_region == pytest.approx(
        {"x": 0.333, "y": 0.557, "width": 0.292, "height": 0.329}
    )
    assert loaded.test_dealer_region is not None
    assert AppSettings.from_dict(loaded.to_dict()) == loaded


def test_send_to_table_is_explicit_and_never_writes_history(
    page, qapp, monkeypatch
) -> None:
    widget, state, _settings = page
    widget._load_example()
    widget._detect()
    completed = []
    state.round_completed.connect(completed.append)
    monkeypatch.setattr(
        QMessageBox, "question",
        staticmethod(lambda *args, **kwargs: QMessageBox.StandardButton.Yes),
    )
    widget._send_to_table()
    qapp.processEvents()
    assert [(card.rank, card.suit) for card in state.player_cards] == [
        ("A", "spades"), ("9", "hearts")
    ]
    assert [(card.rank, card.suit) for card in state.dealer_cards] == [
        ("10", "diamonds"), ("7", "clubs")
    ]
    assert completed == []
    assert state.round_number == 1
    analysis = state.analysis()
    assert analysis is not None
    assert len(analysis.dealer_cards) == 1
    assert analysis.recommended == "STAND"


def test_test_mode_is_distinct_from_live_capture(page) -> None:
    widget, _state, _settings = page
    set_language("en")
    widget.retranslate()
    assert t("test.badge") == "TEST MODE · OFFLINE IMAGE"
    assert t("recognition.mode_live") == "LIVE SCREEN CAPTURE"
    assert widget.regions == {}
