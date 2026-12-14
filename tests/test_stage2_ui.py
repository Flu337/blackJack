"""Stage 2 integration tests: recognition -> engine, manual input, languages."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from PySide6.QtWidgets import QApplication

from config.settings import SettingsStore
from database.db import Database
from i18n import set_language
from recognition.detector import CardDetection
from ui.main_window import MainWindow


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app
    app.processEvents()


@pytest.fixture
def window(qapp, tmp_path):
    set_language("ru")
    store = SettingsStore(tmp_path / "settings.json")
    db = Database(":memory:")
    win = MainWindow(store, db)
    win.show()
    qapp.processEvents()
    yield win, store
    win._quitting = True
    win.close()
    db.close()
    set_language("ru")


def _detection(slot: int, rank: str, confidence: float = 0.97) -> CardDetection:
    return CardDetection(
        slot=slot,
        bbox=(slot * 100, 0, 90, 130),
        rank=rank,
        confidence=confidence,
        margin=0.2,
        uncertain=False,
    )


def test_recognition_feeds_the_shared_engine_without_duplicates(window, qapp) -> None:
    win, _store = window
    page = win.recognition
    page._detections["player"] = [_detection(0, "10"), _detection(1, "6")]
    page._refresh_table("player")
    plan = page._apply_target("player", confirm_all=True, notify=False)
    qapp.processEvents()

    assert plan.additions == [(0, "10"), (1, "6")]
    assert [card.rank for card in win.state.player_cards] == ["10", "6"]

    win.state.add_card_to("dealer", "9")
    analysis = win.state.analysis()
    assert analysis is not None
    assert analysis.player.total == 16
    assert analysis.recommended in {"HIT", "STAND", "DOUBLE", "SURRENDER"}
    assert analysis.summary is not None
    assert 0.0 <= analysis.summary.p_bust <= 1.0

    repeated = page._apply_target("player", confirm_all=True, notify=False)
    assert repeated.additions == []
    assert [card.rank for card in win.state.player_cards] == ["10", "6"]


def test_manual_correction_updates_the_same_card(window, qapp) -> None:
    win, _store = window
    page = win.recognition
    page._detections["player"] = [_detection(0, "A")]
    page._refresh_table("player")
    page._apply_target("player", confirm_all=True, notify=False)
    assert win.state.player_cards[0].rank == "A"

    combo = page._combos["player"][0]
    combo.setCurrentIndex(combo.findData("K"))
    qapp.processEvents()
    assert page._detections["player"][0].rank == "K"

    page._apply_target("player", confirm_all=True, notify=False)
    assert [card.rank for card in win.state.player_cards] == ["K"]
    assert len(win.state.player_cards) == 1


def test_manual_input_remains_a_full_alternative(window) -> None:
    win, _store = window
    win.state.target = "player"
    win.state.add_card("A")
    win.state.add_card("9")
    win.state.target = "dealer"
    win.state.add_card("7")
    assert [card.rank for card in win.state.player_cards] == ["A", "9"]
    assert [card.rank for card in win.state.dealer_cards] == ["7"]
    analysis = win.state.analysis()
    assert analysis is not None
    assert analysis.player.total == 20
    win.state.undo()
    assert [card.rank for card in win.state.dealer_cards] == []


def test_language_switch_is_immediate_and_persistent(window, qapp) -> None:
    win, store = window
    assert win.settings.language == "ru"
    assert win.nav_buttons[0].text() == "Стол"
    assert "Блэкджек" in win.windowTitle()

    combo = win.settings_page.language_combo
    combo.setCurrentIndex(combo.findData("en"))
    qapp.processEvents()
    assert win.settings.language == "en"
    assert win.nav_buttons[0].text() == "Table"
    assert win.nav_buttons[1].text() == "Recognition"
    assert "Blackjack" in win.windowTitle()
    assert win.recognition.tables["player"].horizontalHeaderItem(3).text() == "Confidence"
    assert win.recognition.tables["player"].horizontalHeaderItem(2).text() == "Suit"
    assert store.load().language == "en"

    combo.setCurrentIndex(combo.findData("ru"))
    qapp.processEvents()
    assert win.nav_buttons[0].text() == "Стол"
    assert win.settings_page.language_combo.currentData() == "ru"
    assert store.load().language == "ru"


def test_compact_overlay_uses_recognized_hand(window, qapp) -> None:
    win, _store = window
    win.state.add_card_to("player", "10")
    win.state.add_card_to("player", "7")
    win.state.add_card_to("dealer", "9")
    win.compact.refresh(win.state)
    qapp.processEvents()
    assert win.compact.action_label.text() in {"HIT", "STAND", "DOUBLE", "SURRENDER"}
    assert "ставк" in win.compact.ev_label.text() or "bets" in win.compact.ev_label.text()
