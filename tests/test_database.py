from pathlib import Path

from database.db import Database, RoundRecord
from engine.cards import Card
from engine.rules import Rules


def make_record(**overrides):
    record = RoundRecord(
        player_cards=[Card("10"), Card("A")],
        dealer_cards=[Card("9"), Card("7")],
        player_total=21,
        dealer_total=16,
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
        profile_name="Default (uniform 1/13)",
        source="manual",
    )
    for key, value in overrides.items():
        setattr(record, key, value)
    return record


def test_add_and_fetch():
    db = Database(":memory:")
    try:
        rid = db.add_round(make_record())
        assert rid > 0
        assert db.count_rounds() == 1
        rounds = db.fetch_rounds()
        assert len(rounds) == 1
        stored = rounds[0]
        assert stored.id == rid
        assert [c.rank for c in stored.player_cards] == ["10", "A"]
        assert stored.outcome == "win"
        assert stored.net == 15.0
        assert stored.rules["blackjack_payout"] == 1.5
    finally:
        db.close()


def test_stats():
    db = Database(":memory:")
    try:
        db.add_round(make_record())
        db.add_round(make_record(outcome="loss", net=-10.0, action="HIT"))
        db.add_round(make_record(outcome="push", net=0.0))
        db.add_round(make_record(outcome="surrender", net=-5.0))
        stats = db.stats()
        assert stats.total_rounds == 4
        assert stats.wins == 1
        assert stats.losses == 1
        assert stats.pushes == 1
        assert stats.surrenders == 1
        assert stats.win_rate == 0.25
        assert stats.net_units == 0.0
        assert stats.followed_recommendation == 3
        assert stats.blackjack_wins == 1
        assert -1.0 <= stats.roi <= 1.0
    finally:
        db.close()


def test_card_frequency():
    db = Database(":memory:")
    try:
        db.add_round(make_record())
        db.add_round(make_record(player_cards=[Card("A"), Card("K")]))
        counts = db.card_frequency()
        assert counts["player"]["A"] == 2
        assert counts["player"]["10"] == 1
        assert counts["player"]["K"] == 1
        assert counts["dealer"]["9"] == 2
        assert counts["all"]["A"] == 2
    finally:
        db.close()


def test_observed_vs_theoretical():
    db = Database(":memory:")
    try:
        db.add_round(make_record())
        rows = db.observed_vs_theoretical({"A": 1 / 13, "10": 1 / 13})
        assert len(rows) == 13
        by_rank = {r["rank"]: r for r in rows}
        assert by_rank["A"]["count"] == 1
        assert by_rank["A"]["observed"] == 1 / 4
        assert by_rank["A"]["expected"] == 1 / 13
        assert by_rank["A"]["delta"] > 0
    finally:
        db.close()


def test_delete_and_clear():
    db = Database(":memory:")
    try:
        rid = db.add_round(make_record())
        db.delete_round(rid)
        assert db.count_rounds() == 0
        db.add_round(make_record())
        db.clear_rounds()
        assert db.count_rounds() == 0
    finally:
        db.close()


def test_export_csv(tmp_path: Path):
    db = Database(":memory:")
    try:
        db.add_round(make_record())
        db.add_round(make_record(outcome="push", player_cards=[Card("5"), Card("9")]))
        target = tmp_path / "export.csv"
        assert db.export_csv(target) == 2
        text = target.read_text(encoding="utf-8-sig")
        assert "player_cards" in text.splitlines()[0]
        assert "10" in text
        assert len(text.splitlines()) == 3
    finally:
        db.close()


def test_persistence_on_disk(tmp_path: Path):
    path = tmp_path / "test.db"
    db = Database(path)
    try:
        db.add_round(make_record())
    finally:
        db.close()
    reopened = Database(path)
    try:
        assert reopened.count_rounds() == 1
        assert reopened.fetch_rounds()[0].player_total == 21
    finally:
        reopened.close()


def test_daily_trend():
    db = Database(":memory:")
    try:
        db.add_round(make_record(created_at="2026-01-01T10:00:00"))
        db.add_round(make_record(created_at="2026-01-01T11:00:00", outcome="loss", net=-10.0))
        db.add_round(make_record(created_at="2026-01-02T09:00:00", net=10.0))
        trend = db.daily_trend()
        assert len(trend) == 2
        assert trend[0]["day"] == "2026-01-01"
        assert trend[0]["rounds"] == 2
        assert trend[0]["win_rate"] == 0.5
        assert trend[1]["day"] == "2026-01-02"
    finally:
        db.close()
