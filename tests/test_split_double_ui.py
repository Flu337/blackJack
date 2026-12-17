"""UI integration tests for split hands, double confirmation and settlement."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication, QFrame, QMessageBox, QPushButton

from config.settings import SettingsStore
from database.db import Database
from i18n import set_language, t
from ui.dialogs import EndRoundDialog
from ui.main_window import MainWindow
from ui.state import DOUBLE_COMPLETE, DOUBLE_PENDING_CARD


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
    yield win, db
    win._quitting = True
    win.close()
    db.close()
    set_language("ru")


def _dealer_upcard(win: MainWindow, rank: str = "6") -> None:
    win.state.add_card_to("dealer", rank)


def _confirm_yes(monkeypatch) -> list:
    calls = []

    def question(*args, **kwargs):
        calls.append((args, kwargs))
        return QMessageBox.StandardButton.Yes

    monkeypatch.setattr(QMessageBox, "question", staticmethod(question))
    return calls


def test_double_ui_requires_confirmation_and_then_locks(window, qapp, monkeypatch):
    win, _db = window
    win.state.add_card_to("player", "5")
    win.state.add_card_to("player", "6")
    _dealer_upcard(win)
    qapp.processEvents()

    calls = _confirm_yes(monkeypatch)
    win.table._select_action("DOUBLE")
    qapp.processEvents()
    assert len(calls) == 1
    assert win.state.tracked_play
    hand = win.state.active_hand
    assert hand.stake == 20.0
    assert hand.is_waiting
    assert all(not button.isEnabled() for button in win.table.action_buttons.values())
    assert not win.table.bet_spin.isEnabled()
    assert not win.table.mc_button.isEnabled()

    win.table._add_card("10")
    qapp.processEvents()
    assert win.state.all_hands_complete
    assert hand.is_complete
    assert [card.rank for card in hand.cards] == ["5", "6", "10"]

    # A second card must not be accepted after the one-card double.
    win.table._add_card("5")
    qapp.processEvents()
    assert [card.rank for card in hand.cards] == ["5", "6", "10"]
    assert all(not button.isEnabled() for button in win.table.action_buttons.values())


def test_double_confirmation_can_be_cancelled(window, qapp, monkeypatch):
    win, _db = window
    win.state.add_card_to("player", "5")
    win.state.add_card_to("player", "6")
    _dealer_upcard(win)
    calls = []

    def question(*args, **kwargs):
        calls.append(args)
        return QMessageBox.StandardButton.No

    monkeypatch.setattr(QMessageBox, "question", staticmethod(question))
    win.table._select_action("DOUBLE")
    qapp.processEvents()
    assert calls
    assert not win.state.tracked_play
    assert win.state.active_hand.stake == 10.0
    assert win.state.active_hand.is_ready


def test_split_ui_builds_two_hands_and_supports_active_selection(window, qapp, monkeypatch):
    win, _db = window
    win.state.add_card_to("player", "8")
    win.state.add_card_to("player", "8")
    _dealer_upcard(win)
    _confirm_yes(monkeypatch)
    win.table._select_action("SPLIT")
    qapp.processEvents()

    panels = [
        frame
        for frame in win.table.player_hands_container.findChildren(QFrame)
        if frame.objectName() == "handPanel"
    ]
    assert len(panels) == 2
    assert [bool(panel.property("active")) for panel in panels] == [True, False]
    assert "1" in win.table.player_context.text()
    assert not win.table.bet_spin.isEnabled()

    win.table._add_card("9")
    qapp.processEvents()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    qapp.processEvents()
    assert win.state.hands[0].total == 17
    assert win.state.hands[0].is_ready
    assert win.state.hands[1].is_waiting

    buttons = [
        button
        for button in win.table.player_hands_container.findChildren(QPushButton)
        if button.property("role") == "handSelect"
    ]
    assert len(buttons) == 2
    buttons[1].click()
    qapp.processEvents()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    qapp.processEvents()
    assert win.state.active_hand_index == 1
    panels = [
        frame
        for frame in win.table.player_hands_container.findChildren(QFrame)
        if frame.objectName() == "handPanel"
    ]
    assert [bool(panel.property("active")) for panel in panels] == [False, True]

    win.table._add_card("10")
    qapp.processEvents()
    assert win.state.hands[1].total == 18
    assert win.state.hands[1].is_ready
    assert win.state.analysis().player.total == 18
    assert any(button.isEnabled() for button in win.table.action_buttons.values())


def test_split_probability_summary_is_visibly_approximate(window, qapp):
    win, _db = window
    win.state.add_card_to("player", "8")
    win.state.add_card_to("player", "8")
    _dealer_upcard(win, "6")
    qapp.processEvents()

    analysis = win.state.analysis()
    assert analysis is not None
    assert analysis.recommended == "SPLIT"
    assert analysis.summary_approximate
    table = win.table
    assert table.split_approx_note.isVisible()
    assert table.split_approx_note.text() == t("table.split_probability_approx")
    for key in ("win", "loss", "push", "bust"):
        assert table.metric_values[key].text().startswith("≈ ")
        assert table.bars[key].value_label.text().startswith("≈ ")
    win.compact.refresh(win.state)
    expected = t(
        "compact.win_bust_approx",
        win=f"{analysis.summary.p_win * 100:.1f}",
        bust=f"{analysis.summary.p_bust * 100:.1f}",
    )
    assert win.compact.detail_label.text() == expected

    win.state.new_round()
    win.state.add_card_to("player", "10")
    win.state.add_card_to("player", "6")
    _dealer_upcard(win, "6")
    qapp.processEvents()
    normal = win.state.analysis()
    assert normal is not None
    assert not normal.summary_approximate
    assert not table.split_approx_note.isVisible()
    assert not table.metric_values["win"].text().startswith("≈ ")
    assert not table.bars["win"].value_label.text().startswith("≈ ")
    win.compact.refresh(win.state)
    assert win.compact.detail_label.text() == t(
        "compact.win_bust",
        win=f"{normal.summary.p_win * 100:.1f}",
        bust=f"{normal.summary.p_bust * 100:.1f}",
    )


def test_tracked_end_round_dialog_uses_aggregate_settlement(window, qapp):
    win, _db = window
    state = win.state
    state.add_card_to("player", "8")
    state.add_card_to("player", "8")
    _dealer_upcard(win)
    assert state.apply_action("SPLIT")
    assert state.add_card_to("player", "9") is not None
    assert state.apply_action("STAND")
    assert state.add_card_to("player", "10") is not None
    assert state.apply_action("STAND")
    state.add_card_to("dealer", "10")
    state.add_card_to("dealer", "9")
    qapp.processEvents()

    dialog = EndRoundDialog(state, win)
    assert dialog.settlement is not None
    assert dialog.settlement["bet"] == 20.0
    assert dialog.settlement["net"] == 20.0
    assert dialog.settlement["outcome"] == "win"
    assert not dialog.bet_spin.isEnabled()
    assert not dialog.action_combo.isEnabled()
    assert dialog.action_combo.currentText() == "SPLIT"
    assert dialog.save_button.isEnabled()
    assert "20" in dialog.detected.text()

    dialog.notes_edit.setText("two split wins")
    dialog._accept()
    assert dialog.result is not None
    assert dialog.result["outcome"] == "win"
    assert dialog.result["bet"] == 20.0
    assert dialog.result["net"] == 20.0
    assert dialog.result["action"] == "SPLIT"
    assert dialog.result["notes"] == "two split wins"
    dialog.deleteLater()


def test_tracked_end_round_is_blocked_until_dealer_hand_is_complete(window, qapp):
    win, _db = window
    state = win.state
    state.add_card_to("player", "5")
    state.add_card_to("player", "6")
    _dealer_upcard(win)
    assert state.apply_action("DOUBLE")
    assert state.add_card_to("player", "10") is not None
    qapp.processEvents()

    dialog = EndRoundDialog(state, win)
    assert dialog.settlement is None
    assert not dialog.save_button.isEnabled()
    assert dialog.detected.text() == t("end.dealer_required")
    assert dialog.net_label.text() == "—"
    dialog.deleteLater()


def test_end_round_button_blocks_unfinished_split_hands(window, qapp, monkeypatch):
    win, _db = window
    win.state.add_card_to("player", "8")
    win.state.add_card_to("player", "8")
    _dealer_upcard(win)
    assert win.state.apply_action("SPLIT")
    qapp.processEvents()

    calls = []

    def information(*args, **kwargs):
        calls.append(args)

    monkeypatch.setattr(QMessageBox, "information", staticmethod(information))
    win.table._end_round()
    assert calls
    assert win.state.tracked_play


def test_double_opportunity_panel_and_confirm_button(window, qapp, monkeypatch):
    win, _db = window
    win.state.add_card_to("player", "5")
    win.state.add_card_to("player", "6")
    _dealer_upcard(win, "6")
    qapp.processEvents()
    table = win.table
    state = win.state
    analysis = state.analysis()
    assert analysis is not None
    assert analysis.recommended == "DOUBLE"
    double = analysis.actions["DOUBLE"]
    summary = double.summary
    assert summary is not None

    assert table.action_label.text() == "DOUBLE"
    assert table.double_panel.isVisible()
    assert table.double_indicator.text() == t("table.double_recommended")
    assert table.double_strength.isVisible()
    assert table.double_strength.text() == t("table.double_strong")
    assert table.confirm_double_button.isEnabled()
    assert table.confirm_double_button.text() == t("table.confirm_double")
    assert table.double_stats.text() == t(
        "table.double_stats",
        win=f"{summary.p_win * 100:.1f}",
        loss=f"{summary.p_loss * 100:.1f}",
        push=f"{summary.p_push * 100:.1f}",
        bust=f"{summary.p_bust * 100:.1f}",
    )
    expected_amount = double.ev * win.settings.bet
    amount_text = (
        f"{'+' if expected_amount >= 0 else '-'}${abs(expected_amount):.2f}"
    )
    assert table.double_stake.text() == t(
        "table.double_stake_expected",
        stake=f"${win.settings.bet * 2:.2f}",
        amount=amount_text,
    )

    calls = []

    def question(*args, **kwargs):
        calls.append(args)
        return QMessageBox.StandardButton.Yes

    monkeypatch.setattr(QMessageBox, "question", staticmethod(question))
    table.confirm_double_button.click()
    qapp.processEvents()
    assert calls == []  # the explicit button confirms directly
    assert state.tracked_play
    hand = state.active_hand
    assert hand is not None
    assert hand.status == DOUBLE_PENDING_CARD
    assert hand.stake == 20.0
    assert table.double_indicator.text() == t("table.double_pending")
    assert not table.confirm_double_button.isEnabled()
    assert table.action_label.text() == "—"
    assert not table.action_buttons["HIT"].isEnabled()
    assert state.analysis() is None

    table._add_card("10")
    qapp.processEvents()
    assert hand.status == DOUBLE_COMPLETE
    assert table.double_indicator.text() == t("table.double_complete")
    assert not table.confirm_double_button.isEnabled()
    assert table.action_label.text() == "—"
    assert all(not button.isEnabled() for button in table.action_buttons.values())
    assert state.analysis() is None


def test_double_available_but_not_optimal_indicator(window, qapp):
    win, _db = window
    win.state.add_card_to("player", "10")
    win.state.add_card_to("player", "6")
    _dealer_upcard(win, "6")
    qapp.processEvents()
    table = win.table
    assert table.action_label.text() == "STAND"
    assert table.double_panel.isVisible()
    assert table.double_indicator.text() == t(
        "table.double_available_not_optimal"
    )
    assert not table.double_strength.isVisible()
    assert "61.5%" in table.double_stats.text()
    assert table.confirm_double_button.isEnabled()


def test_double_indicator_and_confirm_labels_in_english(window, qapp):
    win, _db = window
    set_language("en")
    qapp.processEvents()
    win.state.add_card_to("player", "5")
    win.state.add_card_to("player", "6")
    _dealer_upcard(win, "6")
    qapp.processEvents()
    table = win.table
    assert table.double_indicator.text() == "DOUBLE RECOMMENDED"
    assert table.double_strength.text() == "STRONG DOUBLE OPPORTUNITY"
    assert table.confirm_double_button.text() == "CONFIRM DOUBLE"

    table.confirm_double_button.click()
    qapp.processEvents()
    assert table.double_indicator.text() == "DOUBLE PENDING CARD"
    assert table.confirm_double_button.text() == "CONFIRM DOUBLE"
    table._add_card("10")
    qapp.processEvents()
    assert table.double_indicator.text() == "DOUBLE COMPLETE"


def test_double_unavailable_indicator_when_rules_disable_double(window, qapp):
    win, _db = window
    win.settings.rules.double_allowed = False
    win.state.invalidate()
    win.state.add_card_to("player", "5")
    win.state.add_card_to("player", "6")
    _dealer_upcard(win, "6")
    qapp.processEvents()
    table = win.table
    assert not table.action_buttons["DOUBLE"].isEnabled()
    assert table.double_panel.isVisible()
    assert table.double_indicator.text() == t("table.double_unavailable")
    assert not table.confirm_double_button.isEnabled()


def test_untracked_end_round_dialog_keeps_manual_legacy_flow(window, qapp):
    win, _db = window
    state = win.state
    state.add_card_to("player", "10")
    state.add_card_to("player", "9")
    state.add_card_to("dealer", "10")
    state.add_card_to("dealer", "7")
    qapp.processEvents()
    dialog = EndRoundDialog(state, win)
    assert dialog.settlement is None
    assert dialog.bet_spin.isEnabled()
    assert dialog.action_combo.isEnabled()
    dialog.notes_edit.setText("legacy")
    dialog._accept()
    assert dialog.result is not None
    assert dialog.result["outcome"] == "win"
    assert dialog.result["bet"] == 10.0
    assert dialog.result["net"] == 10.0
    dialog.deleteLater()


def test_compact_overlay_follows_the_active_split_hand(window, qapp, monkeypatch):
    win, _db = window
    win.state.add_card_to("player", "8")
    win.state.add_card_to("player", "8")
    _dealer_upcard(win)
    _confirm_yes(monkeypatch)
    win.table._select_action("SPLIT")
    qapp.processEvents()

    win.compact.refresh(win.state)
    assert t("compact.hand_indicator", n=1, total=2) in win.compact.round_label.text()
    assert win.compact.action_label.text() == t("compact.waiting")
    assert win.compact.detail_label.text() == t("table.hand_waiting_split")

    win.table._add_card("9")
    qapp.processEvents()
    win.compact.refresh(win.state)
    assert win.compact.action_label.text() in {"HIT", "STAND", "DOUBLE", "SPLIT"}
    assert "17" in win.compact.player_total.text()


def test_history_page_renders_separate_split_hands(window, qapp):
    win, db = window
    state = win.state
    state.add_card_to("player", "8")
    state.add_card_to("player", "8")
    _dealer_upcard(win)
    assert state.apply_action("SPLIT")
    assert state.add_card_to("player", "9") is not None
    assert state.apply_action("STAND")
    assert state.add_card_to("player", "10") is not None
    assert state.apply_action("STAND")
    state.add_card_to("dealer", "10")
    state.add_card_to("dealer", "9")
    qapp.processEvents()

    record = state.record_round("win", 1.0)
    qapp.processEvents()
    assert db.count_rounds() == 1
    assert " | " in win.history.table.item(0, 1).text()
    assert " / " in win.history.table.item(0, 3).text()
    assert record.player_text == win.history.table.item(0, 1).text()


def test_recognition_cannot_apply_cards_to_a_tracked_split_round(window, qapp, monkeypatch):
    win, _db = window
    win.state.add_card_to("player", "8")
    win.state.add_card_to("player", "8")
    _dealer_upcard(win)
    _confirm_yes(monkeypatch)
    win.table._select_action("SPLIT")
    qapp.processEvents()
    messages = []
    win.recognition.message.connect(messages.append)
    plan = win.recognition._apply_target("player", confirm_all=True, notify=True)
    assert not plan.changed
    assert messages
    assert [card.rank for card in win.state.hands[0].cards] == ["8"]
    assert [card.rank for card in win.state.hands[1].cards] == ["8"]
