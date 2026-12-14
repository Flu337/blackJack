"""SQLite persistence and analytics queries."""

from __future__ import annotations

import csv
import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from config.paths import database_path
from engine.cards import RANKS, Card, rank_value
from engine.rules import Rules

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS rounds (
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
CREATE INDEX IF NOT EXISTS idx_rounds_created ON rounds(created_at);
CREATE INDEX IF NOT EXISTS idx_rounds_outcome ON rounds(outcome);
"""


@dataclass
class RoundRecord:
    id: int | None = None
    created_at: str = ""
    player_cards: list[Card] = field(default_factory=list)
    dealer_cards: list[Card] = field(default_factory=list)
    player_total: int = 0
    dealer_total: int | None = None
    action: str = ""
    recommended: str | None = None
    outcome: str = "push"
    bet: float = 0.0
    net: float = 0.0
    ev: float | None = None
    p_win: float | None = None
    p_loss: float | None = None
    p_push: float | None = None
    p_bust: float | None = None
    rules: dict[str, Any] = field(default_factory=dict)
    profile_name: str = ""
    source: str = "manual"
    notes: str = ""

    def __post_init__(self) -> None:
        if not self.created_at:
            self.created_at = datetime.now().isoformat(timespec="seconds")

    @property
    def player_text(self) -> str:
        return " ".join(_card_label(c) for c in self.player_cards)

    @property
    def dealer_text(self) -> str:
        return " ".join(_card_label(c) for c in self.dealer_cards)

    def to_row(self) -> tuple:
        return (
            self.created_at,
            json.dumps([c.to_dict() for c in self.player_cards]),
            json.dumps([c.to_dict() for c in self.dealer_cards]),
            self.player_total,
            self.dealer_total,
            self.action,
            self.recommended,
            self.outcome,
            float(self.bet),
            float(self.net),
            None if self.ev is None else float(self.ev),
            None if self.p_win is None else float(self.p_win),
            None if self.p_loss is None else float(self.p_loss),
            None if self.p_push is None else float(self.p_push),
            None if self.p_bust is None else float(self.p_bust),
            json.dumps(self.rules),
            self.profile_name,
            self.source,
            self.notes,
        )

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "RoundRecord":
        def cards(text: str) -> list[Card]:
            try:
                return [Card.from_dict(item) for item in json.loads(text)]
            except (ValueError, TypeError, KeyError):
                return []

        def rules(text: str) -> dict:
            try:
                data = json.loads(text)
                return data if isinstance(data, dict) else {}
            except (ValueError, TypeError):
                return {}

        return cls(
            id=row["id"],
            created_at=row["created_at"],
            player_cards=cards(row["player_cards"]),
            dealer_cards=cards(row["dealer_cards"]),
            player_total=row["player_total"],
            dealer_total=row["dealer_total"],
            action=row["action"],
            recommended=row["recommended"],
            outcome=row["outcome"],
            bet=row["bet"],
            net=row["net"],
            ev=row["ev"],
            p_win=row["p_win"],
            p_loss=row["p_loss"],
            p_push=row["p_push"],
            p_bust=row["p_bust"],
            rules=rules(row["rules"]),
            profile_name=row["profile_name"],
            source=row["source"],
            notes=row["notes"],
        )


@dataclass
class Stats:
    total_rounds: int = 0
    wins: int = 0
    losses: int = 0
    pushes: int = 0
    surrenders: int = 0
    net_units: float = 0.0
    total_bet: float = 0.0
    avg_ev: float = 0.0
    followed_recommendation: int = 0
    blackjack_wins: int = 0

    @property
    def win_rate(self) -> float:
        return self.wins / self.total_rounds if self.total_rounds else 0.0

    @property
    def decided_win_rate(self) -> float:
        decided = self.wins + self.losses + self.pushes
        return self.wins / decided if decided else 0.0

    @property
    def roi(self) -> float:
        return self.net_units / self.total_bet if self.total_bet else 0.0

    @property
    def adherence(self) -> float:
        return self.followed_recommendation / self.total_rounds if self.total_rounds else 0.0


def _card_label(card: Card) -> str:
    return f"{card.rank}{card.suit}" if card.suit else card.rank


class Database:
    def __init__(self, path: Path | str | None = None) -> None:
        self.path = str(path) if path is not None else str(database_path())
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        self.conn.commit()

    # ------------------------------------------------------------------
    def close(self) -> None:
        try:
            self.conn.close()
        except sqlite3.Error:
            pass

    def add_round(self, record: RoundRecord) -> int:
        cursor = self.conn.execute(
            """
            INSERT INTO rounds (
                created_at, player_cards, dealer_cards, player_total, dealer_total,
                action, recommended, outcome, bet, net, ev, p_win, p_loss, p_push,
                p_bust, rules, profile_name, source, notes
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            record.to_row(),
        )
        self.conn.commit()
        record.id = int(cursor.lastrowid or 0)
        return record.id

    def count_rounds(self) -> int:
        row = self.conn.execute("SELECT COUNT(*) AS n FROM rounds").fetchone()
        return int(row["n"]) if row else 0

    def fetch_rounds(self, limit: int = 500, offset: int = 0) -> list[RoundRecord]:
        rows = self.conn.execute(
            "SELECT * FROM rounds ORDER BY id DESC LIMIT ? OFFSET ?",
            (int(limit), int(offset)),
        ).fetchall()
        return [RoundRecord.from_row(row) for row in rows]

    def all_rounds(self) -> list[RoundRecord]:
        rows = self.conn.execute("SELECT * FROM rounds ORDER BY id ASC").fetchall()
        return [RoundRecord.from_row(row) for row in rows]

    def delete_round(self, round_id: int) -> None:
        self.conn.execute("DELETE FROM rounds WHERE id = ?", (int(round_id),))
        self.conn.commit()

    def clear_rounds(self) -> None:
        self.conn.execute("DELETE FROM rounds")
        self.conn.commit()

    # ------------------------------------------------------------------
    def stats(self) -> Stats:
        row = self.conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                COALESCE(SUM(CASE WHEN outcome='win' THEN 1 ELSE 0 END),0) AS wins,
                COALESCE(SUM(CASE WHEN outcome='loss' THEN 1 ELSE 0 END),0) AS losses,
                COALESCE(SUM(CASE WHEN outcome='push' THEN 1 ELSE 0 END),0) AS pushes,
                COALESCE(SUM(CASE WHEN outcome='surrender' THEN 1 ELSE 0 END),0) AS surrenders,
                COALESCE(SUM(net),0) AS net,
                COALESCE(SUM(bet),0) AS total_bet,
                COALESCE(AVG(ev),0) AS avg_ev,
                COALESCE(SUM(CASE WHEN action = recommended THEN 1 ELSE 0 END),0) AS followed
            FROM rounds
            """
        ).fetchone()
        if row is None:
            return Stats()
        blackjack_wins = sum(
            1
            for record in self.all_rounds()
            if record.outcome == "win" and len(record.player_cards) == 2 and record.player_total == 21
        )
        return Stats(
            total_rounds=int(row["total"]),
            wins=int(row["wins"]),
            losses=int(row["losses"]),
            pushes=int(row["pushes"]),
            surrenders=int(row["surrenders"]),
            net_units=float(row["net"]),
            total_bet=float(row["total_bet"]),
            avg_ev=float(row["avg_ev"]),
            followed_recommendation=int(row["followed"]),
            blackjack_wins=blackjack_wins,
        )

    def card_frequency(self) -> dict[str, dict[str, int]]:
        counts: dict[str, dict[str, int]] = {
            "player": {r: 0 for r in RANKS},
            "dealer": {r: 0 for r in RANKS},
        }
        for record in self.all_rounds():
            for card in record.player_cards:
                counts["player"][card.rank] += 1
            for card in record.dealer_cards:
                counts["dealer"][card.rank] += 1
        combined = {r: counts["player"][r] + counts["dealer"][r] for r in RANKS}
        counts["all"] = combined
        return counts

    def daily_trend(self, days: int = 30) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            """
            SELECT substr(created_at, 1, 10) AS day,
                   COUNT(*) AS rounds,
                   COALESCE(SUM(CASE WHEN outcome='win' THEN 1 ELSE 0 END),0) AS wins,
                   COALESCE(SUM(CASE WHEN outcome='loss' THEN 1 ELSE 0 END),0) AS losses,
                   COALESCE(SUM(CASE WHEN outcome='push' THEN 1 ELSE 0 END),0) AS pushes,
                   COALESCE(SUM(net),0) AS net
            FROM rounds
            GROUP BY day
            ORDER BY day DESC
            LIMIT ?
            """,
            (int(days),),
        ).fetchall()
        result = []
        for row in rows:
            total = int(row["rounds"])
            result.append(
                {
                    "day": row["day"],
                    "rounds": total,
                    "wins": int(row["wins"]),
                    "losses": int(row["losses"]),
                    "pushes": int(row["pushes"]),
                    "win_rate": (int(row["wins"]) / total) if total else 0.0,
                    "net": float(row["net"]),
                }
            )
        return list(reversed(result))

    def observed_vs_theoretical(self, profile_probs: dict[str, float]) -> list[dict[str, Any]]:
        counts = self.card_frequency()["all"]
        total = sum(counts.values())
        rows = []
        for rank in RANKS:
            observed = counts[rank] / total if total else 0.0
            expected = float(profile_probs.get(rank, 0.0))
            rows.append(
                {
                    "rank": rank,
                    "count": counts[rank],
                    "observed": observed,
                    "expected": expected,
                    "delta": observed - expected,
                }
            )
        return rows

    def export_csv(self, path: Path | str) -> int:
        records = self.all_rounds()
        with open(path, "w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            writer.writerow(
                [
                    "id", "timestamp", "player_cards", "dealer_cards",
                    "player_total", "dealer_total", "action", "recommended",
                    "outcome", "bet", "net", "ev", "p_win", "p_loss", "p_push",
                    "p_bust", "profile", "source", "notes",
                ]
            )
            for r in records:
                writer.writerow(
                    [
                        r.id, r.created_at, r.player_text, r.dealer_text,
                        r.player_total, r.dealer_total, r.action, r.recommended,
                        r.outcome, f"{r.bet:.2f}", f"{r.net:.2f}",
                        "" if r.ev is None else f"{r.ev:.6f}",
                        "" if r.p_win is None else f"{r.p_win:.6f}",
                        "" if r.p_loss is None else f"{r.p_loss:.6f}",
                        "" if r.p_push is None else f"{r.p_push:.6f}",
                        "" if r.p_bust is None else f"{r.p_bust:.6f}",
                        r.profile_name, r.source, r.notes,
                    ]
                )
        return len(records)


__all__ = ["Database", "RoundRecord", "Stats", "SCHEMA_VERSION"]
