"""Create and verify an isolated v1.0.0-style fixture for the CI upgrade test.

This helper is intentionally CI-only.  It refuses to touch the real user data
directory unless the fixture is placed inside the runner's temporary folder,
so release verification never reads or writes a developer's local database.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import sys
from pathlib import Path

V1_SCHEMA = """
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

OLD_COLUMNS = (
    "id",
    "created_at",
    "player_cards",
    "dealer_cards",
    "player_total",
    "dealer_total",
    "action",
    "recommended",
    "outcome",
    "bet",
    "net",
    "ev",
    "p_win",
    "p_loss",
    "p_push",
    "p_bust",
    "rules",
    "profile_name",
    "source",
    "notes",
)

RULES = {
    "dealer_hits_soft_17": True,
    "blackjack_payout": 1.2,
    "double_allowed": True,
    "double_after_split": False,
    "split_allowed": True,
    "max_splits": 2,
    "hit_split_aces": True,
    "resplit_aces": False,
    "surrender_allowed": False,
    "surrender_fraction": 0.4,
    "dealer_peek": False,
}

PROFILES = {
    "Default (uniform 1/13)": {
        "name": "Default (uniform 1/13)",
        "description": "Independent uniform ranks; ten cards = 4/13 combined.",
        "weights": {
            "A": 1.0,
            "2": 1.0,
            "3": 1.0,
            "4": 1.0,
            "5": 1.0,
            "6": 1.0,
            "7": 1.0,
            "8": 1.0,
            "9": 1.0,
            "10": 1.0,
            "J": 1.0,
            "Q": 1.0,
            "K": 1.0,
        },
    },
    "Upgrade Fixture Profile": {
        "name": "Upgrade Fixture Profile",
        "description": "Non-uniform fixture profile used by the upgrade test.",
        "weights": {
            "A": 2.0,
            "2": 1.0,
            "3": 1.0,
            "4": 1.0,
            "5": 0.5,
            "6": 1.5,
            "7": 1.0,
            "8": 0.8,
            "9": 1.0,
            "10": 1.2,
            "J": 1.0,
            "Q": 1.0,
            "K": 1.0,
        },
    },
}

SETTINGS = {
    "version": 3,
    "rules": RULES,
    "profiles": PROFILES,
    "active_profile": "Upgrade Fixture Profile",
    "bet": 25.0,
    "mc_samples": 10_000,
    "always_on_top": False,
    "compact_opacity": 0.81,
    "minimize_to_tray": False,
    "show_compact_on_start": False,
    "last_page": "history",
    "language": "en",
    "recognition_player_region": {
        "left": 120,
        "top": 240,
        "width": 320,
        "height": 180,
    },
    "recognition_dealer_region": {
        "left": 120,
        "top": 40,
        "width": 320,
        "height": 160,
    },
    "recognition_threshold": 0.67,
    "recognition_auto_scan": False,
    "recognition_interval_ms": 2000,
    "test_player_region": {
        "x": 0.333,
        "y": 0.557,
        "width": 0.292,
        "height": 0.329,
    },
    "test_dealer_region": {
        "x": 0.333,
        "y": 0.114,
        "width": 0.292,
        "height": 0.329,
    },
}

HISTORY_ROWS = (
    {
        "created_at": "2026-01-15T10:00:00",
        "player_cards": [{"rank": "10", "suit": "spades"}, {"rank": "9", "suit": "hearts"}],
        "dealer_cards": [{"rank": "10", "suit": "clubs"}, {"rank": "8", "suit": "diamonds"}],
        "player_total": 19,
        "dealer_total": 18,
        "action": "STAND",
        "recommended": "STAND",
        "outcome": "win",
        "bet": 25.0,
        "net": 25.0,
        "ev": 0.42,
        "p_win": 0.70,
        "p_loss": 0.25,
        "p_push": 0.05,
        "p_bust": 0.0,
        "rules": RULES,
        "profile_name": "Upgrade Fixture Profile",
        "source": "manual",
        "notes": "upgrade fixture row 1",
    },
    {
        "created_at": "2026-01-15T10:05:00",
        "player_cards": [{"rank": "10", "suit": "hearts"}, {"rank": "6", "suit": "spades"}],
        "dealer_cards": [{"rank": "9", "suit": "clubs"}, {"rank": "K", "suit": "diamonds"}],
        "player_total": 16,
        "dealer_total": 19,
        "action": "HIT",
        "recommended": "STAND",
        "outcome": "loss",
        "bet": 25.0,
        "net": -25.0,
        "ev": -0.18,
        "p_win": 0.30,
        "p_loss": 0.65,
        "p_push": 0.05,
        "p_bust": 0.30,
        "rules": RULES,
        "profile_name": "Upgrade Fixture Profile",
        "source": "manual",
        "notes": "upgrade fixture row 2",
    },
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def history_digest(rows: list[dict]) -> str:
    payload = json.dumps(rows, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _default_data_dir() -> Path:
    local_app_data = os.environ.get("LOCALAPPDATA")
    base = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
    return (base / "BlackjackAssistant").resolve()


def _guard(data_dir: Path) -> None:
    if os.environ.get("CI", "").lower() != "true":
        raise SystemExit(
            "Refusing to run: this fixture is for CI only and must not touch a user profile"
        )
    runner_temp = os.environ.get("RUNNER_TEMP")
    if not runner_temp:
        raise SystemExit("Refusing to run: RUNNER_TEMP is not set")
    root = Path(runner_temp).resolve()
    try:
        data_dir.resolve().relative_to(root)
    except ValueError:
        raise SystemExit(
            "Refusing to run: the fixture data directory must be inside RUNNER_TEMP"
        ) from None
    if data_dir.resolve() == _default_data_dir():
        raise SystemExit(
            "Refusing to run: the fixture must not use the real BlackjackAssistant data directory"
        )


def _row_dicts(conn: sqlite3.Connection) -> list[dict]:
    conn.row_factory = sqlite3.Row
    query = "SELECT " + ", ".join(OLD_COLUMNS) + " FROM rounds ORDER BY id"
    return [dict(row) for row in conn.execute(query)]


def seed(data_dir: Path, state_path: Path) -> int:
    _guard(data_dir)
    if data_dir.exists():
        shutil.rmtree(data_dir)
    data_dir.mkdir(parents=True)

    settings_path = data_dir / "settings.json"
    settings_path.write_text(
        json.dumps(SETTINGS, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    db_path = data_dir / "blackjack.db"
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(V1_SCHEMA)
        conn.execute("PRAGMA user_version = 1")
        insert = (
            "INSERT INTO rounds ("
            + ", ".join(OLD_COLUMNS[1:])
            + ") VALUES ("
            + ",".join("?" for _ in OLD_COLUMNS[1:])
            + ")"
        )
        for row in HISTORY_ROWS:
            values = []
            for column in OLD_COLUMNS[1:]:
                value = row[column]
                if column in ("player_cards", "dealer_cards", "rules"):
                    value = json.dumps(value, ensure_ascii=False)
                values.append(value)
            conn.execute(insert, values)
        conn.commit()
        rows_before = _row_dicts(conn)
    finally:
        conn.close()

    state = {
        "data_dir": str(data_dir.resolve()),
        "db_sha256": sha256_file(db_path),
        "history_sha256": history_digest(rows_before),
        "settings_sha256": sha256_file(settings_path),
        "settings": SETTINGS,
        "rows": rows_before,
    }
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        "UPGRADE FIXTURE SEEDED: "
        f"db_sha256={state['db_sha256']} history_sha256={state['history_sha256']} "
        f"settings_rows={len(rows_before)}"
    )
    return 0


def verify(data_dir: Path, state_path: Path) -> int:
    _guard(data_dir)
    state = json.loads(state_path.read_text(encoding="utf-8"))
    if Path(state["data_dir"]).resolve() != data_dir.resolve():
        raise SystemExit("Upgrade fixture path mismatch")

    settings_path = data_dir / "settings.json"
    if not settings_path.exists():
        raise SystemExit("Settings file disappeared during upgrade")
    settings_after = json.loads(settings_path.read_text(encoding="utf-8"))
    if settings_after != state["settings"]:
        changed = sorted(
            key
            for key in set(settings_after) | set(state["settings"])
            if settings_after.get(key) != state["settings"].get(key)
        )
        raise SystemExit(f"Settings changed during upgrade: {changed}")

    db_path = data_dir / "blackjack.db"
    if not db_path.exists():
        raise SystemExit("Database disappeared during upgrade")
    conn = sqlite3.connect(db_path)
    try:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version != 2:
            raise SystemExit(f"Expected schema version 2 after upgrade, found {version}")
        columns = {row[1] for row in conn.execute("PRAGMA table_info(rounds)")}
        if "hands_json" not in columns:
            raise SystemExit("Migrated database is missing hands_json")
        rows_after = _row_dicts(conn)
        if rows_after != state["rows"]:
            raise SystemExit("Historical round rows changed during upgrade")
        hand_values = [
            row[0] for row in conn.execute("SELECT hands_json FROM rounds ORDER BY id")
        ]
        if any(value != "[]" for value in hand_values):
            raise SystemExit("Legacy rows did not receive empty hand snapshots")
    finally:
        conn.close()

    backups = sorted(data_dir.glob("blackjack.db.pre-v2-*.bak"))
    if not backups:
        raise SystemExit("Pre-migration database backup was not created")
    backup = backups[-1]
    backup_hash = sha256_file(backup)
    backup_conn = sqlite3.connect(backup)
    try:
        backup_version = backup_conn.execute("PRAGMA user_version").fetchone()[0]
        backup_columns = {
            row[1] for row in backup_conn.execute("PRAGMA table_info(rounds)")
        }
        backup_rows = _row_dicts(backup_conn)
        if backup_version != 1 or "hands_json" in backup_columns:
            raise SystemExit("Pre-migration backup does not have the v1 schema")
        if backup_rows != state["rows"]:
            raise SystemExit("Pre-migration backup rows do not match the original database")
    finally:
        backup_conn.close()

    content_hash = history_digest(rows_after)
    if content_hash != state["history_sha256"]:
        raise SystemExit("Historical content hash changed during upgrade")
    print(
        "UPGRADE FIXTURE OK: "
        f"settings_preserved=true rows={len(rows_after)} schema_version=2 "
        f"history_sha256={content_hash} db_sha256_before={state['db_sha256']} "
        f"db_sha256_after={sha256_file(db_path)} backup_sha256={backup_hash} "
        f"backup_file={backup.name}"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in ("seed", "verify"):
        sub = subparsers.add_parser(command)
        sub.add_argument("--data-dir", type=Path, required=True)
        sub.add_argument("--state", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "seed":
        return seed(args.data_dir, args.state)
    return verify(args.data_dir, args.state)


if __name__ == "__main__":
    sys.exit(main())
