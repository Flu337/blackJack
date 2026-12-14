"""Stage 3 session controls, history safety and Monte Carlo visibility."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from config.settings import SettingsStore
from database.db import Database
from engine.analysis import analyze
from i18n import set_language
from ui.main_window import MainWindow
from ui.mc_dialog import MonteCarloDialog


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
    yield win, db
    win._quitting = True
    win.close()
    db.close()
    set_language("ru")


def _played_state(win) -> None:
    win.state.add_card_to("player", "10")
    win.state.add_card_to("player", "Q")
    win.state.add_card_to("dealer", "6")


def test_reset_rounds_never_deletes_history(window, qapp, monkeypatch) -> None:
    win, db = window
    _played_state(win)
    win.state.record_round("win", 10.0)
    qapp.processEvents()
    assert db.count_rounds() == 1

    monkeypatch.setattr(
        QMessageBox, "question",
        staticmethod(lambda *args, **kwargs: QMessageBox.StandardButton.Yes),
    )
    win.table._reset_rounds()

    assert win.state.player_cards == []
    assert win.state.dealer_cards == []
    assert win.state.round_number == 0
    assert db.count_rounds() == 1


def test_reset_rounds_can_be_cancelled(window, monkeypatch) -> None:
    win, _db = window
    _played_state(win)
    win.state.round_number = 7
    monkeypatch.setattr(
        QMessageBox, "question",
        staticmethod(lambda *args, **kwargs: QMessageBox.StandardButton.No),
    )
    win.table._reset_rounds()
    assert win.state.round_number == 7
    assert len(win.state.player_cards) == 2


def test_clear_history_is_separate_and_confirmed(window, qapp, monkeypatch) -> None:
    win, db = window
    _played_state(win)
    win.state.record_round("win", 10.0)
    qapp.processEvents()
    assert db.count_rounds() == 1

    monkeypatch.setattr(
        QMessageBox, "question",
        staticmethod(lambda *args, **kwargs: QMessageBox.StandardButton.Yes),
    )
    win.history._clear_all()
    assert db.count_rounds() == 0


def test_new_round_and_undo_do_not_touch_history(window, qapp) -> None:
    win, db = window
    _played_state(win)
    win.state.record_round("push", 10.0)
    qapp.processEvents()
    assert db.count_rounds() == 1
    assert win.state.round_number == 2

    win.state.undo()  # record_round cleared the hand; undo is a safe no-op
    win.state.add_card_to("player", "9")
    win.state.add_card_to("player", "9")
    assert len(win.state.player_cards) == 2
    win.state.undo()
    assert len(win.state.player_cards) == 1
    assert db.count_rounds() == 1


def test_monte_carlo_receives_only_the_upcard(window, monkeypatch) -> None:
    win, _db = window
    win.state.add_card_to("player", "10")
    win.state.add_card_to("player", "6")
    win.state.add_card_to("dealer", "10")
    win.state.add_card_to("dealer", "7")
    analysis = win.state.analysis()
    assert analysis is not None
    dialog = MonteCarloDialog(analysis, win.state, win.settings)
    monkeypatch.setattr("ui.mc_dialog.SimulationWorker.start", lambda self: None)
    dialog._run()
    assert dialog.worker is not None
    assert [card.rank for card in dialog.worker.dealer_cards] == ["10"]
    dialog.deleteLater()


def test_engine_recommendation_for_full_dealer_hand_is_ignored_by_state() -> None:
    # Direct lower-level analyze intentionally accepts a final dealer hand;
    # the shared UI state must pass only the upcard.  This assertion documents
    # the distinction and guards against accidentally reverting GameState.
    from ui.state import GameState
    from config.settings import AppSettings
    from engine.cards import Card

    state = GameState(AppSettings())
    state.player_cards = [Card("10"), Card("6")]
    state.dealer_cards = [Card("10"), Card("7")]
    a = state.analysis()
    assert a is not None
    assert len(a.dealer_cards) == 1
    assert a.recommended == "SURRENDER"
    assert analyze(state.player_cards, state.dealer_cards, state.settings.rules,
                   state.settings.active()).recommended in {"STAND", "HIT", "SURRENDER"}


def test_database_survives_restart(tmp_path) -> None:
    path = tmp_path / "history.db"
    first = Database(path)
    try:
        first.add_round(_record())
    finally:
        first.close()
    second = Database(path)
    try:
        assert second.count_rounds() == 1
    finally:
        second.close()


def _record():
    from database.db import RoundRecord
    from engine.cards import Card
    from engine.rules import Rules

    return RoundRecord(
        player_cards=[Card("10"), Card("9")],
        dealer_cards=[Card("10"), Card("7")],
        player_total=19,
        dealer_total=17,
        action="STAND",
        recommended="STAND",
        outcome="win",
        bet=10.0,
        net=10.0,
        rules=Rules().to_dict(),
        profile_name="Default (uniform 1/13)",
    )
