"""Additive schema v2 migration and lossless split-round persistence tests."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from database.db import Database, HandRecord, RoundRecord
from engine.cards import Card
from engine.rules import Rules

OLD_SCHEMA = """
CREATE TABLE rounds (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    player_cards TEXT NOT NULL,
    dealer_cards TEXT NOT NULL,
    player_total INTEGER NOT NULL,
    dealer_total INTEGER,
    action TEXT NOT NULL,
    recommended TEXT,
    outcome TEXT NOT NULL,
    bet REAL NOT NULL DEFAULT 0,
    net REAL NOT NULL DEFAULT 0,
    ev REAL,
    p_win REAL,
    p_loss REAL,
    p_push REAL,
    p_bust REAL,
    rules TEXT NOT NULL DEFAULT '{}',
    profile_name TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT 'manual',
    notes TEXT NOT NULL DEFAULT ''
);
CREATE INDEX idx_rounds_created ON rounds(created_at);
CREATE INDEX idx_rounds_outcome ON rounds(outcome);
"""


def make_v1_database(path: Path) -> None:
    conn = sqlite3.connect(path)
    try:
        conn.executescript(OLD_SCHEMA)
        conn.execute("PRAGMA user_version = 1")
        conn.execute(
            """
            INSERT INTO rounds (
                created_at, player_cards, dealer_cards, player_total, dealer_total,
                action, recommended, outcome, bet, net, ev, p_win, p_loss, p_push,
                p_bust, rules, profile_name, source, notes
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                "2026-01-01T10:00:00",
                json.dumps([Card("10").to_dict(), Card("9").to_dict()]),
                json.dumps([Card("10").to_dict(), Card("8").to_dict()]),
                19,
                18,
                "STAND",
                "STAND",
                "win",
                10.0,
                10.0,
                0.4,
                0.7,
                0.2,
                0.1,
                0.0,
                json.dumps(Rules().to_dict()),
                "Default (uniform 1/13)",
                "manual",
                "legacy row",
            ),
        )
        conn.commit()
    finally:
        conn.close()


def test_v1_database_is_backed_up_and_rows_preserved(tmp_path: Path) -> None:
    path = tmp_path / "blackjack.db"
    make_v1_database(path)

    db = Database(path)
    try:
        assert db.last_migration_backup is not None
        backup = db.last_migration_backup
        assert backup.exists()
        assert backup.read_bytes() == path.read_bytes() or backup.stat().st_size > 0

        # The backup still has the v1 shape and the original row.
        old = sqlite3.connect(backup)
        try:
            assert old.execute("PRAGMA user_version").fetchone()[0] == 1
            cols = {row[1] for row in old.execute("PRAGMA table_info(rounds)")}
            assert "hands_json" not in cols
            assert old.execute("SELECT COUNT(*) FROM rounds").fetchone()[0] == 1
        finally:
            old.close()

        cols = {row[1] for row in db.conn.execute("PRAGMA table_info(rounds)")}
        assert "hands_json" in cols
        assert db.conn.execute("PRAGMA user_version").fetchone()[0] == 2
        records = db.fetch_rounds()
        assert len(records) == 1
        assert records[0].notes == "legacy row"
        assert [card.rank for card in records[0].player_cards] == ["10", "9"]
        assert records[0].hands == []
        assert records[0].outcome == "win"
    finally:
        db.close()

    # Reopening a migrated database must not create another backup.
    reopened = Database(path)
    try:
        assert reopened.last_migration_backup is None
        assert len(list(tmp_path.glob("blackjack.db.pre-v2-*.bak"))) == 1
        assert reopened.count_rounds() == 1
    finally:
        reopened.close()


def _split_record() -> RoundRecord:
    return RoundRecord(
        player_cards=[Card("8"), Card("10")],
        dealer_cards=[Card("6"), Card("10"), Card("9")],
        player_total=18,
        dealer_total=25,
        action="SPLIT",
        recommended="SPLIT",
        outcome="win",
        bet=20.0,
        net=20.0,
        ev=0.4,
        p_win=0.6,
        p_loss=0.3,
        p_push=0.1,
        p_bust=0.1,
        rules=Rules().to_dict(),
        profile_name="Default (uniform 1/13)",
        source="manual",
        notes="split round",
        hands=[
            HandRecord(
                cards=[Card("8"), Card("10")],
                total=18,
                soft=False,
                natural=False,
                stake=10.0,
                from_split=True,
                actions=["STAND"],
                action="STAND",
                recommended="STAND",
                outcome="win",
                net=10.0,
                ev=0.3,
                p_win=0.6,
                p_loss=0.3,
                p_push=0.1,
                p_bust=0.0,
            ),
            HandRecord(
                cards=[Card("8"), Card("10")],
                total=18,
                soft=False,
                natural=False,
                stake=10.0,
                from_split=True,
                actions=["STAND"],
                action="STAND",
                recommended="STAND",
                outcome="win",
                net=10.0,
                ev=0.3,
                p_win=0.6,
                p_loss=0.3,
                p_push=0.1,
                p_bust=0.0,
            ),
        ],
    )


def test_split_hand_snapshots_roundtrip_in_sqlite() -> None:
    db = Database(":memory:")
    try:
        db.add_round(_split_record())
        stored = db.fetch_rounds()[0]
        assert len(stored.hands) == 2
        assert all(hand.from_split for hand in stored.hands)
        assert all(hand.stake == 10.0 for hand in stored.hands)
        assert all([card.rank for card in hand.cards] == ["8", "10"] for hand in stored.hands)
        assert stored.bet == 20.0
        assert stored.net == 20.0
        assert stored.hands[0].outcome == "win"
    finally:
        db.close()


def test_split_card_frequency_includes_every_hand() -> None:
    db = Database(":memory:")
    try:
        db.add_round(_split_record())
        counts = db.card_frequency()
        assert counts["player"]["8"] == 2
        assert counts["player"]["10"] == 2
        assert counts["player"]["A"] == 0
    finally:
        db.close()


def test_split_twenty_one_is_not_reported_as_a_blackjack_win() -> None:
    db = Database(":memory:")
    try:
        split = _split_record()
        split.hands[0].cards = [Card("A"), Card("10")]
        split.hands[0].total = 21
        split.hands[0].natural = False
        split.hands[1].cards = [Card("A"), Card("10")]
        split.hands[1].total = 21
        split.hands[1].natural = False
        db.add_round(split)
        db.add_round(
            RoundRecord(
                player_cards=[Card("A"), Card("K")],
                dealer_cards=[Card("10"), Card("8")],
                player_total=21,
                dealer_total=18,
                action="STAND",
                recommended="STAND",
                outcome="win",
                bet=10.0,
                net=15.0,
                rules=Rules().to_dict(),
            )
        )
        stats = db.stats()
        assert stats.total_rounds == 2
        assert stats.blackjack_wins == 1
    finally:
        db.close()


def test_csv_export_keeps_original_columns_and_adds_hands(tmp_path: Path) -> None:
    db = Database(":memory:")
    try:
        db.add_round(_split_record())
        target = tmp_path / "split.csv"
        assert db.export_csv(target) == 1
        lines = target.read_text(encoding="utf-8-sig").splitlines()
        header = lines[0].split(",")
        assert "player_cards" in header
        assert header[-1] == "hands"
        assert "SPLIT" in lines[1]
        assert "8" in lines[1]
    finally:
        db.close()
