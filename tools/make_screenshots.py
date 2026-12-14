"""Generate README screenshots using the real Windows Qt platform plugin."""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
TEMP = Path(tempfile.mkdtemp(prefix="blackjack-shots-"))
os.environ["BLACKJACK_ASSISTANT_DATA_DIR"] = str(TEMP)
os.environ.setdefault("QT_QPA_PLATFORM", "windows")

from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from config.settings import SettingsStore  # noqa: E402
from database.db import Database, RoundRecord  # noqa: E402
from engine.cards import Card  # noqa: E402
from engine.rules import Rules  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402
from ui.theme import apply_theme  # noqa: E402


def seed(db: Database, profile_name: str) -> None:
    rules = Rules().to_dict()
    samples = [
        ("win", [Card("A", "spades"), Card("8", "hearts")], [Card("6", "clubs"), Card("10", "diamonds")], 19, 16, 1.0),
        ("loss", [Card("10", "hearts"), Card("7", "clubs")], [Card("9", "diamonds"), Card("8", "spades")], 17, 17, -1.0),
        ("win", [Card("A", "diamonds"), Card("9", "clubs")], [Card("5", "hearts"), Card("10", "spades")], 20, 15, 1.0),
        ("push", [Card("10", "spades"), Card("9", "hearts")], [Card("9", "clubs"), Card("10", "diamonds")], 19, 19, 0.0),
        ("win", [Card("A", "hearts"), Card("K", "spades")], [Card("7", "diamonds"), Card("9", "clubs")], 21, 16, 1.5),
        ("loss", [Card("8", "clubs"), Card("7", "hearts")], [Card("10", "spades"), Card("Q", "diamonds")], 15, 20, -1.0),
        ("win", [Card("9", "spades"), Card("Q", "hearts")], [Card("5", "clubs"), Card("10", "diamonds")], 19, 15, 1.0),
        ("push", [Card("A", "clubs"), Card("8", "diamonds")], [Card("8", "hearts"), Card("10", "clubs")], 19, 18, 0.0),
        ("win", [Card("7", "spades"), Card("6", "diamonds")], [Card("9", "hearts"), Card("7", "clubs")], 13, 16, 1.0),
        ("surrender", [Card("10", "clubs"), Card("6", "spades")], [Card("A", "hearts"), Card("K", "diamonds")], 16, 21, -0.5),
        ("win", [Card("A", "spades"), Card("7", "diamonds")], [Card("6", "hearts"), Card("10", "clubs")], 18, 16, 1.0),
        ("loss", [Card("9", "clubs"), Card("5", "hearts")], [Card("8", "spades"), Card("10", "hearts")], 14, 18, -1.0),
        ("win", [Card("10", "hearts"), Card("Q", "clubs")], [Card("7", "spades"), Card("9", "diamonds")], 20, 16, 1.0),
        ("win", [Card("A", "diamonds"), Card("9", "spades")], [Card("6", "clubs"), Card("8", "hearts")], 20, 14, 1.0),
    ]
    for outcome, player, dealer, player_total, dealer_total, net in samples:
        db.add_round(
            RoundRecord(
                player_cards=player,
                dealer_cards=dealer,
                player_total=player_total,
                dealer_total=dealer_total,
                action="STAND",
                recommended="STAND",
                outcome=outcome,
                bet=10.0,
                net=net * 10.0,
                ev=0.1,
                p_win=0.5,
                p_loss=0.4,
                p_push=0.1,
                p_bust=0.2,
                rules=rules,
                profile_name=profile_name,
                source="manual",
            )
        )


def main() -> int:
    shots = ROOT / "docs" / "screenshots"
    shots.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    apply_theme(app)
    store = SettingsStore()
    settings = store.load()
    db = Database()
    seed(db, settings.active().name)
    window = MainWindow(store, db)
    window.resize(1440, 1000)
    window.show()
    QTest.qWait(250)

    window.open_page(0)
    state = window.state
    state.set_target("player")
    state.add_card("A", "spades")
    state.add_card("8", "hearts")
    state.set_target("dealer")
    state.add_card("6", "clubs")
    state.set_target("player")
    window.table.refresh()
    QTest.qWait(150)
    window.grab().save(str(shots / "table.png"))

    window.open_page(1)
    QTest.qWait(180)
    window.grab().save(str(shots / "recognition.png"))

    window.open_page(2)
    window.test_recognition._load_example()
    window.test_recognition._detect()
    window.test_recognition._refresh_all()
    QTest.qWait(200)
    window.grab().save(str(shots / "test-recognition.png"))

    window.open_page(3)
    QTest.qWait(180)
    window.grab().save(str(shots / "analytics.png"))

    window.open_page(4)
    QTest.qWait(180)
    window.grab().save(str(shots / "history.png"))

    window.open_page(5)
    QTest.qWait(180)
    window.grab().save(str(shots / "settings.png"))

    window.compact.apply_settings(settings)
    window.compact.refresh(state)
    window.compact.show()
    QTest.qWait(180)
    window.compact.grab().save(str(shots / "compact.png"))

    window._quitting = True
    window.compact.hide()
    window.close()
    db.close()
    print("Saved screenshots to", shots)
    shutil.rmtree(TEMP, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
