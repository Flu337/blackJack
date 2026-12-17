# Test Report — Blackjack Assistant RADMIR RP 1.0.1

- Date: 2026-12-18
- Local host: Windows x64
- Python: 3.12 · PySide6 6.12.1 · NumPy 2.5.4 · OpenCV 4.13.0 ·
  MSS 10.2.0 · pytest 9.2.0
- Windows CI: GitHub Actions `windows-latest`, Python 3.12, PyInstaller 6.22.3,
  Inno Setup 6

## 1. Result

```text
.venv\Scripts\python.exe -m pytest -q
286 passed
```

No test was skipped and no failure was ignored. The same suite runs in the
Windows GitHub Actions workflow before the release artifacts are built.

## 2. SPLIT and DOUBLE validation

The v1.0.1 tests cover:

- SPLIT EV with a round-wide `max_splits` limit and an optional re-split
  decision;
- split-hand natural/surrender restrictions, split-ace locking and DAS;
- independent split cards, totals, stakes, recommendations and active-hand
  selection;
- DOUBLE recommendation only when its EV exceeds every other available action;
- situations where HIT or STAND is better than DOUBLE and weak/strong dealer
  upcard differences;
- exactly one additional card after DOUBLE and automatic locking in
  `DOUBLE_COMPLETE`;
- one-card DOUBLE bust probabilities and doubled-stake monetary results;
- each hand can be doubled at most once;
- DOUBLE after split permitted only with DAS;
- DOUBLE disabled by table rules;
- full per-action probability summaries, including win/loss/push/bust;
- SPLIT probability summaries are flagged as approximate in the engine and shown
  with `≈` values plus an explicit localized note in the table, compact overlay
  and offline Test Recognition final summary; ordinary non-split summaries are
  not marked approximate.

## 3. Mathematical validation

`tests/test_math_validation.py` and the new DOUBLE/SPLIT regression files
validate the engine against deterministic examples and published blackjack
expectations:

- hard, soft and multi-ace totals; natural blackjack versus an ordinary 21;
- dealer distributions for S17/H17 and upcards 6, 10 and Ace;
- custom independent-generation profiles and rank-restricted card models;
- standalone hit/stand/double/split/surrender EV;
- reference decisions for HIT, STAND, DOUBLE, SPLIT and SURRENDER;
- win/loss/push totals and dealer-natural settlement;
- separation of the dealer upcard from hole/final cards in state and Monte Carlo;
- one-card DOUBLE outcome distributions and corrected bust probability.

The configured "independent generation" model is still the application's own
normalized rank-weight model. RADMIR's server-side generator has not been
inspected or verified.

## 4. Sessions, database and migration

- New Round, Undo, End Round, Reset Rounds and Clear History remain covered.
- Reset Rounds is independent of saved SQLite history.
- Settings, probability profiles and saved rounds survive restart.
- Additive schema v2 preserves all legacy round columns and rows.
- A v1 database creates a local `blackjack.db.pre-v2-*.bak` backup before
  migration.
- Legacy history rows remain intact and receive empty `hands_json` values;
  split/double rounds persist ordered per-hand snapshots.
- The Windows CI workflow seeds an isolated v1.0.0-style fixture with custom
  settings, two probability profiles and SQLite history, records its physical
  database hash and logical historical content, upgrades from v1.0.0 to v1.0.1,
  verifies the migration and confirms settings and history are preserved.

## 5. Recognition, Unicode and UI

- All 52 bundled card identities are recognized.
- A dedicated regression test copies the assets into a directory containing
  Cyrillic characters and verifies all 52 identities from that path.
- Rank/suit detection at several card sizes, scene scales and overlap levels.
- Duplicate prevention, confidence review, manual correction and repeated
  captures.
- Offline PNG/JPG/JPEG import, saved regions and explicit transfer.
- No history write from recognition or Test Recognition.
- All six pages, compact mode, menus, dialogs and status text are covered by UI
  regression tests.
- Russian and English catalogs maintain key parity; Russian remains the default.

## 6. Windows packaging and installer verification

The Windows CI workflow:

- runs the complete pytest suite and source `--selftest`;
- builds one-file and one-folder PyInstaller bundles;
- verifies packaged EXEs with `--selftest`;
- compiles the bilingual Inno Setup installer;
- creates the portable ZIP, source ZIP and checksum manifest;
- verifies version metadata (`1.0.1`) and SHA-256/size integrity;
- extracts and runs the portable ZIP application;
- silently installs the real installer, runs the installed application
  self-test, uninstalls it and verifies user-data preservation;
- installs separately with `/LANG=english` and `/LANG=russian`, verifies the
  language reported by Inno Setup, the localized Start-menu uninstall shortcut,
  the installed application self-test and clean uninstall for each language.

The v1.0.1 installed application self-test includes SPLIT and DOUBLE checks, so
the upgraded application verifies both new features as part of the in-place
upgrade test.

## 7. Remaining limitations

- Live RADMIR RP compatibility remains unverified.
- Recognition is heuristic and depends on card artwork, scale, contrast and
  overlap; suit recognition is best-effort.
- Monte Carlo is disabled while a split/double round is tracked and does not
  model re-splitting.
- The aggregate SPLIT probability summary still uses a two-hand, no-re-split
  approximation; it is marked with `≈` and an explicit note in the UI, while
  per-hand split EV uses the configured split context.
- Re-split EV uses the remaining round-wide budget but not joint contention with
  other unfinished hands.
- Windows installer testing is automated on a clean GitHub runner; the local
  workstation's existing v1.0.0 installation is intentionally not modified by
  the tests.
- The executables are unsigned, so Windows SmartScreen may warn.
