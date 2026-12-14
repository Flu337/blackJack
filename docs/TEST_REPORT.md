# Test Report — Blackjack Assistant RADMIR RP 1.0.0

Date: 2026-12-14  
Host: Windows 11 x64 (build 26300)  
Python: 3.12.10 · PySide6 6.12.1 · NumPy 2.5.4 · OpenCV 4.13.0 ·
MSS 10.2.0 · PyInstaller 6.22.3 · pytest 9.2.0

## 1. Result

```text
.venv\Scripts\python.exe -m pytest -q
233 passed in 26.09s
```

No test was skipped and no failure was ignored. The suite was also executed by
`build.bat` immediately before the final executables were produced.

## 2. Mathematical validation

`tests/test_math_validation.py` (23 independent checks) validates the engine
against deterministic examples and published blackjack expectations:

- hard, soft and multi-ace totals; natural blackjack versus an ordinary 21;
- dealer distributions for S17 upcards 6, 10 and Ace;
- S17 versus H17 behaviour and blackjack probabilities for ten-value/Ace upcards;
- custom independent-generation profiles (including rank-restricted models);
- stand EV, double EV derived independently, and surrender at −0.5;
- reference decisions: 20 vs 6 STAND, 11 vs 6 DOUBLE, 16 vs 10 SURRENDER,
  8-8 vs 10 SPLIT, soft 18 vs 9 HIT, soft 19 vs 6 STAND, natural STAND;
- win/loss/push validity and totals;
- dealer natural and player bust settlement;
- separation of the dealer upcard from hole/final cards in the shared UI state;
- settlement using the complete dealer hand.

The core recommendation path passes only `dealer_cards[:1]` to the analysis
engine. Monte Carlo uses the same upcard-only input. The complete dealer hand is
used only for settlement and history. Tests explicitly prove that adding a hole
card does not change the recommendation.

The configured “independent generation” model is the application's own
normalized rank-weight model. RADMIR's server-side random generator has not been
inspected or verified.

## 3. Sessions and database

`tests/test_stage3_sessions.py` and `tests/test_database.py` cover:

- New Round, Undo, End Round and restart recovery;
- Reset Rounds clears the hand and sets the session counter to zero;
- Reset Rounds leaves SQLite history untouched;
- Clear History is a separate, explicitly confirmed action;
- probability profiles, settings and database survive restart;
- no automatic history write from recognition or Test Recognition.

## 4. Recognition tests

`tests/test_recognition.py` and `tests/test_offline_test_ui.py` cover:

- all 52 card identities from the bundled SVG artwork;
- rank and best-effort suit detection at several card sizes and scene scales;
- synthetic three-card rows with partial overlap;
- player and dealer regions, independent captures and repeated captures;
- duplicate prevention through slot tracking and generation changes;
- low-confidence/uncertain results and explicit confirmation;
- manual rank and suit correction, removal of false detections;
- PNG, JPG and JPEG import;
- saved relative region configurations;
- final engine summary and explicit transfer to the table;
- no database/history write during the test workflow;
- clear TEST MODE versus LIVE SCREEN CAPTURE labelling.

This is offline/synthetic validation. **Live RADMIR RP compatibility remains
UNVERIFIED** because the game was unavailable. The tests do not claim to
reproduce RADMIR's card skins, animations or capture behaviour.

## 5. Localization and UI

- Russian and English catalogs each contain 480 keys with parity.
- Russian is the default language; live switching and persistence are tested.
- Cyrillic and Latin text render in the application and in installer tests.
- Qt standard dialogs are translated.
- All six pages, compact mode, menus, dialogs, status text and recognition
  workflows are covered by UI regression tests.
- All 52 card faces and the card back are bundled and rendered from SVG assets.

## 6. Installer and packaging verification

Final artifacts were built locally and checked:

| Check | Result |
| --- | --- |
| Portable one-file `--selftest` | exit 0 |
| One-folder `--selftest` | exit 0 |
| Extracted Windows-x64 ZIP `--selftest` | exit 0 |
| Russian silent install, launch, selftest | exit 0 |
| English silent install, launch, selftest | exit 0 |
| Russian/English uninstall | exit 0; install folder removed |
| Data marker in `%LOCALAPPDATA%\BlackjackAssistant` after uninstall | preserved |
| Upgrade from v0.2.0 | exit 0 |
| SQLite database SHA-256 before/after upgrade | unchanged |
| User data after upgrade and uninstall | preserved |

Windows 10 was not available as a separate test host. The installer targets
Windows 10/11 x64 and uses standard Inno Setup and PyInstaller tooling.

## 7. Final local artifact hashes

```text
BlackjackAssistant.exe
  98,086,648 bytes
  b306f0666c75423b679a8efbe13d89a14eb5eecdbd605cd4bbb1e3958997efbb

BlackjackAssistant-Setup.exe
  68,246,403 bytes
  5da8195376a19395c7f28642580b70cca722c2a745eff1d5d84e0345c649f47d

BlackjackAssistant-Windows-x64.zip
  97,972,258 bytes
  d699d427e682fefe4e4aa4a4e7ea893d01dc7b9a2bb2c0ea244171337bf7edbe
```

The source archive hash is recorded in `dist/RELEASE_CHECKSUMS.txt` and on the
GitHub release, because this report is itself inside that archive.

## 8. Remaining limitations

- Live RADMIR RP compatibility is unverified.
- Recognition is heuristic and depends on card art, contrast, scale and overlap.
- Suit recognition is best-effort; rank is the primary signal.
- Interactive split hands are not implemented; SPLIT EV is modelled and one
  player hand is evaluated at a time. Monte Carlo does not re-split.
- The application's independent-generation profiles do not verify or reproduce
  the game's server-side generator.
- Executables are not code-signed, so Windows SmartScreen may warn.
