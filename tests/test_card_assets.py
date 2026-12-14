"""Validation for the bundled 52-card SVG deck and suit-aware UI cards."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from PySide6.QtCore import QCoreApplication, QEvent, QRectF, QSize, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

from database.db import Database, RoundRecord
from engine.analysis import analyze
from engine.cards import Card
from engine.profile import ProbabilityProfile
from engine.rules import Rules
from config.settings import AppSettings
from ui.card_assets import (
    RANKS,
    SUITS,
    all_card_assets,
    asset_root,
    card_svg_path,
    normalize_rank,
    suit_icon,
)
from ui.state import GameState
from ui.widgets import CardRow, CardView


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app
    app.processEvents()


def _opaque_pixels(image: QImage) -> int:
    count = 0
    for y in range(0, image.height(), 3):
        for x in range(0, image.width(), 3):
            if image.pixelColor(x, y).alpha() > 8:
                count += 1
    return count


def test_complete_deck_exists_and_is_unique() -> None:
    paths = all_card_assets()
    assert len(paths) == 52
    assert len(set(paths)) == 52
    assert {path.name for path in paths} == {
        f"{suit}_{rank}.svg" for suit in SUITS for rank in RANKS
    }
    assert (asset_root() / "back.svg").is_file()

    hashes: dict[str, str] = {}
    for path in paths:
        payload = path.read_bytes()
        assert len(payload) > 1_500
        digest = hashlib.sha256(payload).hexdigest()
        assert digest not in hashes, f"{path.name} duplicates {hashes.get(digest)}"
        hashes[digest] = path.name


@pytest.mark.parametrize("suit", SUITS)
@pytest.mark.parametrize("rank", RANKS)
def test_every_card_is_local_vector_art(qapp, rank: str, suit: str) -> None:
    path = card_svg_path(rank, suit)
    assert path.is_file()
    assert path == asset_root() / f"{suit}_{rank}.svg"
    source = path.read_text(encoding="utf-8")
    assert "<text" not in source.lower()
    assert "<image" not in source.lower()
    assert "http://" not in source.lower().replace("http://www.w3.org/2000/svg", "")
    assert "https://" not in source.lower()
    assert "href=" not in source.lower()
    assert "@font-face" not in source.lower()
    assert source.count("<path") >= 3

    renderer = QSvgRenderer(str(path))
    assert renderer.isValid()
    assert renderer.defaultSize() == QSize(300, 420)


@pytest.mark.parametrize("size", ((48, 67), (86, 120), (172, 240)))
def test_all_52_cards_render_at_ui_sizes(qapp, size: tuple[int, int]) -> None:
    width, height = size
    for path in all_card_assets():
        renderer = QSvgRenderer(str(path))
        assert renderer.isValid(), path.name
        image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        renderer.render(painter, QRectF(0, 0, width, height))
        painter.end()
        assert not image.isNull()
        assert _opaque_pixels(image) > (width * height) // 100, path.name


def test_card_view_and_card_row_use_real_assets(qapp) -> None:
    view = CardView(Card("A", "spades"), width=86, height=120)
    view.resize(86, 120)
    assert not view.grab().isNull()
    assert view.size() == QSize(86, 120)

    back = CardView(Card("A", "spades"), width=52, height=73, face_down=True)
    back.resize(52, 73)
    assert not back.grab().isNull()

    row = CardRow(width=86, height=120)
    row.set_cards([Card("A", "spades"), Card("10", "hearts")])
    qapp.processEvents()
    cards = row.findChildren(CardView)
    assert len(cards) == 2

    row.set_cards([Card("A", "spades")], hole_card=True)
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    qapp.processEvents()
    assert len(row.findChildren(CardView)) == 2

    row.resize(520, 130)
    assert not row.grab().isNull()


def test_suit_is_visual_only_and_repeats_are_allowed() -> None:
    settings = AppSettings()
    state = GameState(settings)
    state.add_card("A", "hearts")
    state.add_card("A", "hearts")
    state.add_card("A", "hearts")
    assert [card.suit for card in state.player_cards] == ["hearts"] * 3
    assert all(card.rank == "A" for card in state.player_cards)

    rules = Rules()
    profile = ProbabilityProfile()
    spades = analyze(
        [Card("10", "spades"), Card("6", "spades")],
        [Card("9", "clubs")],
        rules,
        profile,
    )
    hearts = analyze(
        [Card("10", "hearts"), Card("6", "hearts")],
        [Card("9", "diamonds")],
        rules,
        profile,
    )
    assert spades.recommended == hearts.recommended
    assert spades.recommended_ev == pytest.approx(hearts.recommended_ev)
    assert spades.summary.p_bust == pytest.approx(hearts.summary.p_bust)


def test_database_preserves_visual_suits() -> None:
    db = Database(":memory:")
    try:
        db.add_round(
            RoundRecord(
                player_cards=[Card("A", "spades"), Card("K", "hearts")],
                dealer_cards=[Card("9", "clubs"), Card("8", "diamonds")],
                player_total=21,
                dealer_total=17,
                action="STAND",
                recommended="STAND",
                outcome="win",
                bet=10.0,
                net=15.0,
                ev=0.7,
                p_win=0.8,
                p_loss=0.1,
                p_push=0.1,
                p_bust=0.0,
                rules=Rules().to_dict(),
                profile_name="Test",
                source="manual",
            )
        )
        rounds = db.fetch_rounds()
        assert len(rounds) == 1
        assert [card.suit for card in rounds[0].player_cards] == ["spades", "hearts"]
        assert [card.suit for card in rounds[0].dealer_cards] == ["clubs", "diamonds"]
    finally:
        db.close()


def test_suit_icon_is_vector_drawn(qapp) -> None:
    icon = suit_icon("hearts", 18, "#c56e68")
    assert not icon.isNull()
    pixmap = icon.pixmap(18, 18)
    assert not pixmap.isNull()
    assert pixmap.width() >= 18


def test_rank_normalization() -> None:
    assert normalize_rank("10") == "10"
    assert normalize_rank("T") == "10"
    assert normalize_rank(9) == "9"
    assert normalize_rank("a") == "A"
    assert card_svg_path("T", "HEARTS").name == "hearts_10.svg"
