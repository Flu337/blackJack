# PROJECT STATUS — Blackjack Assistant RADMIR RP

**Version:** 0.1.1  
**Stage:** 1 — core Windows application  
**Status:** Implemented, tested and packaged  
**Date:** 2026-12-14  
**Target:** Windows 10/11, 64-bit

---

## 1. Stage 1 scope

The application is a local, manual-entry blackjack assistant for the RADMIR RP
independent-draw model. It calculates hand values, exact action expected values,
probabilities, recommendations and Monte Carlo estimates; records completed
rounds in SQLite; and displays history and analytics.

**Not included in Stage 1:** screen capture, OCR, OpenCV, automatic card
recognition and game integration. No Stage 2 feature has been implemented.

## 2. Implemented features

### Table and input

- [x] Manual player card entry.
- [x] Manual dealer card entry.
- [x] Player/dealer input target selector.
- [x] Card buttons for `2`–`10`, `J`, `Q`, `K`, `A`.
- [x] Undo and clear cards.
- [x] New round and end round.
- [x] Optional bet amount.
- [x] Card visuals rendered by the application (no external image dependency).
- [x] Hard/soft totals and ace handling.
- [x] Blackjack and bust detection.

### Mathematics and recommendations

- [x] Separate testable engine package with no GUI dependency.
- [x] Exact dealer outcome distribution (17–21, bust, natural blackjack).
- [x] Dealer stands/hits soft 17 according to configured rules.
- [x] Dealer-peek conditioning and renormalization after a passed peek.
- [x] Exact EV for HIT, STAND, DOUBLE, SPLIT and SURRENDER.
- [x] Action availability follows configured table rules.
- [x] Recommendation by highest EV among available actions.
- [x] Win/loss/push probabilities for the recommended action.
- [x] Bust probability and probabilities of reaching 17–21.
- [x] Expected value explanation with the next-best action and EV gap.
- [x] Independent card draws; no counting or deck-removal adjustment.
- [x] Configurable per-rank probability profiles, normalized to 100%.
- [x] Monte Carlo simulation with six configured sample sizes.
- [x] Simulation runs off the GUI thread with progress and cancellation.
- [x] Exact and Monte Carlo results are displayed together for comparison.

### Interface

- [x] Professional charcoal and felt-green desktop UI built with PySide6.
- [x] Complete local SVG deck: 52 unique card faces plus a custom card back.
- [x] Rank and suit selection, with automatic suit assignment when unknown.
  Suits are visual only and never change card probabilities.
- [x] Felt blackjack table with dealer/player card rows, hole-card back and
  persistent hand totals.
- [x] Suit and rank artwork is bundled locally; no runtime network requests.
- [x] Recommendation panel with win/loss/push, bust, total and dealer-bust bars.
- [x] Action EV comparison.
- [x] Compact overlay window with always-on-top toggle, opacity slider,
  dragging, resizing and a close/hide button.
- [x] System tray menu and minimize-to-tray behavior.
- [x] Analytics page with KPI tiles, card distribution and daily trends.
- [x] History page with CSV export, selected-row deletion and clear-all.
- [x] Settings page for table rules, probability profiles, simulation defaults,
  betting and interface preferences.
- [x] Settings persisted as JSON with atomic replacement and corrupt-file backup.

### Storage and analytics

- [x] SQLite database in `%LOCALAPPDATA%\BlackjackAssistant`.
- [x] Rounds store timestamp, cards, totals, action, recommendation, outcome,
  bet, net, EV, probabilities, rules, profile, source and notes.
- [x] Total rounds, wins, losses, pushes, win rate, net units, ROI and
  recommendation adherence.
- [x] Combined, player and dealer card frequencies.
- [x] Observed card distribution compared with the active theoretical profile.
- [x] Daily historical trend table and chart.
- [x] CSV export with UTF-8 BOM for spreadsheet compatibility.
- [x] No network access.

## 3. Architecture

```text
main.py
  └── ui/
        ├── main_window.py       application shell, navigation, tray
        ├── table_page.py        manual entry and recommendation display
        ├── analytics_page.py    KPI dashboard, distributions, trends
        ├── history_page.py      saved rounds and CSV export
        ├── settings_page.py     rules, profiles, interface and paths
        ├── compact_window.py    always-on-top overlay
        ├── mc_dialog.py         worker thread and simulation dialog
        ├── state.py             shared game state and round recording
        ├── dialogs.py           end-round result dialog
        ├── widgets.py           painted cards, tiles, bars, charts
        ├── theme.py             dark palette and stylesheet
        └── icon.py              fallback painted application icon

engine/
  ├── cards.py                   ranks, suits and Card
  ├── hand.py                    totals, aces, soft/hard values, blackjack
  ├── profile.py                 normalized probability profiles
  ├── rules.py                   configurable table rules
  ├── dealer.py                  exact dealer final-hand distribution
  ├── ev.py                      exact EV, analysis, settlement, recommendation
  ├── simulator.py               vectorized Monte Carlo and cancellation
  └── analysis.py                public engine re-exports

database/
  └── db.py                      schema, persistence, stats, frequencies, trends, CSV

config/
  ├── paths.py                   application directories and constants
  └── settings.py                AppSettings and atomic SettingsStore

assets/                          app.ico, app.png
tests/                           pytest suite
build.bat                        reproducible one-file and one-folder build
```

GUI, mathematics and storage are kept separate. The engine can be imported and
tested without creating a QApplication.

`ui/card_assets.py` resolves the bundled SVG deck in `assets/cards/`; the deck is
also generated reproducibly by `tools/generate_card_assets.py`. All 53 assets are
packaged by the existing `--add-data "assets;assets"` build option.

## 4. Dependencies

Runtime:

| Package | Version |
|---|---|
| Python | 3.12.10 (development/build environment) |
| PySide6 | 6.12.1 |
| NumPy | 2.5.4 |

Development/build:

| Package | Version |
|---|---|
| PyInstaller | 6.22.3 |
| Pytest | 9.2.0 |

`requirements.txt` pins these versions. No screen-capture or OCR dependency is
included.

## 5. Tests and verification

### Automated tests

Command:

```bat
python -m pytest -q
```

Result:

```text
152 passed in 0.98s
```

Coverage includes:

- Card values and rank handling.
- Ace combinations, hard/soft totals and soft-to-hard transitions.
- Bust and blackjack detection.
- Probability profile normalization and custom weights.
- Dealer distribution and peek conditioning.
- Exact action EV and recommendation behavior.
- Rule-gated action availability.
- Natural blackjack payouts with and without a dealer peek.
- Dealer-known-blackjack result handling.
- Monte Carlo agreement with exact EV, probability sums, seeded reproducibility,
  progress callbacks and cancellation.
- SQLite add/fetch/stats/frequency/trend/export/persistence/deletion.
- Settings round-trip, validation and corruption handling.

### Packaged verification

Both packaged executables were run from a different working directory with
`--selftest`:

```text
dist\BlackjackAssistant.exe                              -> exit 0
dist\BlackjackAssistantOnedir\BlackjackAssistantOnedir.exe -> exit 0
```

The self-test imports and exercises the engine, settings, database and UI in an
offscreen temporary data directory, and logs:

```text
SELFTEST OK: engine, settings, database, ui
```

A visible-window smoke test was also run:

```text
dist\BlackjackAssistant.exe --smoke-window -> exit 0
```

The smoke test opens the real window, processes the Qt event loop for 2.5
seconds and quits normally.

### Installer verification

`build_installer.bat` compiled `dist\BlackjackAssistant-Setup.exe` with Inno
Setup 6.7.3. The final installer was tested in a temporary per-user directory:

```text
setup silent install                    -> exit 0
installed BlackjackAssistant.exe --selftest -> exit 0
installed BlackjackAssistant.exe --smoke-window -> exit 0
install over existing version           -> exit 0
silent uninstall                        -> exit 0
install directory removed               -> true
Desktop and Start Menu shortcuts removed -> true
%LOCALAPPDATA%\BlackjackAssistant marker -> preserved
```

The launch-after-install option is provided by the installer's post-install
checkbox. Upgrade-in-place uses the same Inno Setup `AppId` and preserves user
data because the installer never targets `%LOCALAPPDATA%`.

## 6. Build artifacts

Built with PyInstaller 6.22.3 on Windows, Python 3.12.10, 64-bit.

| Artifact | Path | Size |
|---|---|---:|
| One-file EXE | `dist\BlackjackAssistant.exe` | 59,526,831 bytes (56.8 MiB) |
| One-folder launcher | `dist\BlackjackAssistantOnedir\BlackjackAssistantOnedir.exe` | 4,638,676 bytes |
| One-folder distribution | `dist\BlackjackAssistantOnedir\` | 150,720,944 bytes (143.7 MiB) total |
| Windows installer | `dist\BlackjackAssistant-Setup.exe` | 42,034,302 bytes (40.1 MiB) |

Both builds use:

- `--windowed` (no console window).
- The application icon from `assets\app.ico`.
- `--add-data "assets;assets"` so the icon is available at runtime.
- PyInstaller's embedded Python runtime; no Python installation is required on
  the target computer.

`build.bat` creates a virtual environment, installs pinned dependencies, runs
the test suite and rebuilds both variants from source.

`build_installer.bat` runs that build and then compiles the Inno Setup script.
The installer source is the PyInstaller one-folder output. The installed
launcher is named `BlackjackAssistant.exe`; the one-folder build directory also
retains its original `BlackjackAssistantOnedir.exe` launcher for direct portable
use.

Settings and the database are created automatically under:

```text
%LOCALAPPDATA%\BlackjackAssistant\
```

## 7. Mathematical model and assumptions

### Card generation

Default rank probabilities:

- Ace through 9: `1/13` each.
- 10, J, Q, K combined: `4/13`.

Draws are independent. Previously observed cards do not alter future draws. The
application performs no card counting, no Hi-Lo adjustment, no remaining-deck
tracking and no removal of drawn cards.

Users can edit all 13 rank weights. Weights are normalized at calculation time;
a profile must contain at least one positive weight. Profiles are saved by name.

This distribution is an explicit configurable assumption about RADMIR card
generation, not a verified description of the server implementation.

### Exact engine

- Dealer final outcomes are computed recursively from the entered cards and the
  active distribution.
- EV is computed in units of the original bet.
- Natural blackjack uses the configured payout.
- Split EV recursively models the configured re-split limit and split-ace rules.
- When a dealer peek is enabled and only the upcard is known, the natural
  blackjack branch is excluded and the remaining distribution is normalized.
  The UI reports the excluded probability.
- Ties use a lower-variance tie-break order; the engine does not select an
  unavailable action.

### Monte Carlo

- Vectorized NumPy simulation, chunked at 50,000 samples.
- Supported sample sizes: 10K, 50K, 100K, 250K, 500K and 1M.
- The worker runs in a QThread; progress is reported and cancellation is checked
  between chunks.
- Dealer-natural rejection sampling is applied when the exact analysis is
  conditioned on a passed peek.
- The simulation uses optimal hit/stand/double policy from the exact calculator.
- SPLIT simulation uses two hands and does not re-split. The exact engine should
  be used as the reference for split EV.

## 8. Known issues and limitations

1. **Split hands are not tracked interactively.** The table records one live
   player hand. SPLIT EV is calculated and recommended, but the UI does not
   create separate hand panels for each split hand.
2. **SPLIT probability summary covers two hands.** Re-splits are included in
   exact split EV but not expanded in the displayed two-hand probability
   summary.
3. **Monte Carlo SPLIT does not re-split.** This is documented in the simulation
   result; exact EV does model configured re-splits.
4. **Rules are user assumptions.** RADMIR's real rules and generator are not
   verified. Incorrect configured rules will produce incorrect recommendations.
5. **No automatic input.** Stage 1 requires manual card entry.
6. **Unsigned executable.** Windows SmartScreen may warn on first launch.
7. **English-only UI.** No localization is included; the Stage 2 localization
   work should keep engine and UI strings separate.
8. **No installer signing certificate.** The Inno Setup installer is unsigned.

These limitations do not affect the core Stage 1 workflows: manual entry, exact
mathematics, recommendations, simulation, persistence and analytics.

## 9. How to build the EXE

From the project directory on Windows:

```bat
build.bat
```

The script:

1. Creates `.venv` if it does not exist.
2. Installs `requirements.txt`.
3. Runs `python -m pytest -q`.
4. Cleans `build` and `dist`.
5. Builds the one-file executable.
6. Builds the one-folder executable.
7. Compiles `installer\BlackjackAssistant.iss` with Inno Setup 6.

Outputs:

```text
dist\BlackjackAssistant.exe
dist\BlackjackAssistantOnedir\BlackjackAssistantOnedir.exe
dist\BlackjackAssistant-Setup.exe
```

Inno Setup 6 is a build-only dependency. Install it with:

```bat
winget install --id JRSoftware.InnoSetup --exact
```

For a manual build, use the PyInstaller commands in `README.md`.

## 10. Stage 2 remaining work

Stage 2 is not started. Planned work:

- Select and bind to the game window or a screen region.
- Implement local screen capture on Windows, including DPI and multi-monitor
  handling.
- Build a card-recognition pipeline (template matching, classical vision or a
  lightweight local model as appropriate).
- Recognize rank and suit, with confidence scores and manual correction.
- Detect dealer/player zones, newly dealt cards and round boundaries.
- Feed recognized cards into the existing `GameState` and engine without
  duplicating mathematical logic.
- Add capture/recognition settings and a privacy-safe local-only workflow.
- Add recognition tests and end-to-end tests with recorded screenshots/fixtures.
- Extend packaging for any additional runtime dependencies.
- Verify that no network access or game-process injection is introduced.

## 11. Handoff checklist

- [x] Full source code in the project workspace.
- [x] Working one-file EXE.
- [x] Working one-folder EXE.
- [x] Working Windows installer.
- [x] `build.bat`.
- [x] `build_installer.bat`.
- [x] Inno Setup configuration in `installer/`.
- [x] GitHub Actions build and release workflows.
- [x] `.gitignore` excludes local data, secrets, virtual environments and builds.
- [x] `requirements.txt`.
- [x] Automated tests passing.
- [x] Packaged self-test and visible smoke test passing.
- [x] `README.md`.
- [x] `PROJECT_STATUS.md`.
- [x] Source ZIP archive (`BlackjackAssistant-Source.zip`).
- [x] Release packages: portable EXE, Windows installer and source ZIP.

Stage 2 should begin from the existing engine and `GameState` integration points;
the mathematics, storage and recommendation layers do not need to be rewritten.
