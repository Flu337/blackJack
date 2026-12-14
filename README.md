# Blackjack Assistant RADMIR RP

A local Windows desktop assistant for manually entered blackjack hands, built for
the RADMIR RP independent-draw card model.

**Stage 1 only.** This build does not capture the screen, does not use OCR or
OpenCV, and does not read cards from the game. All cards are entered by hand.

The application is an offline calculator and record keeper. It is not connected
to a game server and does not guarantee any table result.

---

## Screenshots

![Blackjack table](docs/screenshots/table.png)

![Compact mode](docs/screenshots/compact.png)

![Analytics](docs/screenshots/analytics.png)

## Features

- Realistic local SVG playing cards for all 52 rank/suit combinations, with a
  custom card back and automatic suit assignment when the suit is unknown.
- Blackjack-inspired felt table with dealer/player card rows and a compact,
  readable recommendation rail.
- Manual player and dealer card entry (`2`-`10`, `J`, `Q`, `K`, `A`).
- Player/dealer input target, undo, clear, bet, new round and end round.
- Automatic hard/soft totals, ace handling and blackjack detection.
- Exact dealer outcome distribution, including 17-21, bust and natural blackjack.
- Exact expected value for HIT, STAND, DOUBLE, SPLIT and SURRENDER.
- Recommendation with EV, win/loss/push, bust probability and a short explanation.
- Dealer-peek conditioning: when a peek is enabled, the dealer-natural branch is
  excluded and probability mass is renormalized.
- Monte Carlo simulation at 10K, 50K, 100K, 250K, 500K and 1M samples.
- Simulations run in a worker thread with progress and cancellation.
- SQLite round history, CSV export, analytics dashboard and historical trends.
- Configurable rules and editable card-probability profiles.
- Dark interface, compact always-on-top overlay, opacity control and system tray.
- Settings and data stored locally under `%LOCALAPPDATA%\BlackjackAssistant`.

## Requirements

- Windows 10 or Windows 11, 64-bit.
- Python 3.12+ for running from source or rebuilding.
- The packaged EXE does **not** require Python on the target PC.

Dependencies are pinned in `requirements.txt`:

- PySide6 6.12.1
- NumPy 2.5.4
- PyInstaller 6.22.3 (build only)
- Pytest 9.2.0 (tests only)

## Run from source

```bat
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python main.py
```

Run the test suite:

```bat
python -m pytest -q
```

A packaged-style self-test is also available:

```bat
python main.py --selftest
```

## Build the EXE

Run:

```bat
build.bat
```

The script creates `.venv`, installs dependencies, runs the tests, then builds:

- `dist\BlackjackAssistant.exe` — one-file, windowed, no console.
- `dist\BlackjackAssistantOnedir\BlackjackAssistantOnedir.exe` — one-folder,
  windowed, no console.

Equivalent manual commands:

```bat
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
    --name BlackjackAssistant --icon assets\app.ico ^
    --add-data "assets;assets" main.py

python -m PyInstaller --noconfirm --clean --onedir --windowed ^
    --name BlackjackAssistantOnedir --icon assets\app.ico ^
    --add-data "assets;assets" main.py
```

The executables are unsigned. Windows SmartScreen may show a warning on first
launch; this build has no code-signing certificate.

## Windows installer

[Inno Setup 6](https://jrsoftware.org/isinfo.php) is required only on the build
machine. Install it once, then run:

```bat
build_installer.bat
```

The script runs `build.bat` (tests, one-file EXE and one-folder bundle), then
compiles `installer\BlackjackAssistant.iss`. Outputs:

- `dist\BlackjackAssistant.exe` — portable one-file build.
- `dist\BlackjackAssistant-Setup.exe` — Windows installer.

The installer provides folder selection, a Desktop shortcut, a Start Menu
shortcut, uninstall support, an optional launch-after-install checkbox and
upgrade-in-place support. It installs the PyInstaller one-folder bundle and
uses a stable application ID so later versions upgrade the existing install.
User data under `%LOCALAPPDATA%\BlackjackAssistant` is never removed by upgrade
or uninstall.

Silent install and uninstall are supported by the standard Inno Setup flags:

```bat
BlackjackAssistant-Setup.exe /VERYSILENT /CURRENTUSER /DIR="C:\Apps\BlackjackAssistant"
"C:\Apps\BlackjackAssistant\unins000.exe" /VERYSILENT
```

## How to use

1. Enter the dealer upcard first.
2. Enter the player's cards. Use the Player/Dealer toggle to switch hands.
3. The recommendation, action EVs, win/loss/push probabilities, bust probability
   and dealer distribution update immediately.
4. Click the action you actually took. This is recorded with the round, but it
   does not automatically change the entered cards.
5. Use **Monte Carlo simulation** to compare a sampled estimate with the exact EV.
   The selected sample count becomes the new default.
6. Click **End round** to record the result. If the dealer hand is complete, the
   result is detected automatically; otherwise choose the observed outcome.
7. Review saved rounds in **History** and aggregate results in **Analytics**.

The compact window is opened with **Ctrl+M** or the sidebar button. It can be
pinned, dragged, resized, made transparent, and hidden while the application
continues to run in the system tray. Use the tray menu to reopen or quit.

Keyboard shortcuts:

- `Ctrl+1` — Table
- `Ctrl+2` — Analytics
- `Ctrl+3` — History
- `Ctrl+4` — Settings
- `Ctrl+M` — toggle compact window
- `Ctrl+Z` — undo the last entered card

## Card-generation model

The default profile treats every rank as equally likely:

| Group | Probability |
|---|---:|
| A, 2, 3, 4, 5, 6, 7, 8, 9 | 1/13 each |
| 10, J, Q, K combined | 4/13 |

Each draw is independent. Previously seen cards are **not** removed and no
card-counting or remaining-deck adjustment is performed. Past cards never lower
the probability of future cards in this model.

Users can edit the 13 per-rank weights and save named profiles. Weights are
normalized to 100% before use. This distribution is a configurable assumption
about RADMIR card generation, not a verified description of the server's source
code.

## Configurable rules

The default table configuration is:

- Dealer stands on soft 17 (S17).
- Blackjack pays 3:2.
- Double allowed on any first two cards.
- Double after split allowed.
- Split allowed, up to 3 splits.
- Hit split aces: off.
- Re-split aces: off.
- Late surrender allowed, losing half the bet.
- Dealer peeks for blackjack.

Every rule can be changed in **Settings**. The engine never recommends an action
that the configured rules disable.

## Data storage

Default location:

```text
%LOCALAPPDATA%\BlackjackAssistant\
  blackjack.db       SQLite database
  settings.json      rules, profiles, preferences
  logs\app.log       rotating application log
  exports\           default CSV export folder
```

Set `BLACKJACK_ASSISTANT_DATA_DIR` to use a different data folder, for example
for testing or a portable setup.

## Tests

The automated suite covers card values, aces, soft/hard totals, blackjack,
busts, probability profiles, the exact EV engine, dealer-peek conditioning,
recommendations, Monte Carlo agreement with the exact engine, cancellation,
database persistence, CSV export, analytics queries and settings round-trips.

Current result for this build: **152 passed**.

The packaged EXE additionally supports `--selftest`, which imports the engine,
settings, database and UI in an offscreen temporary data directory.

## Project layout

```text
.
├── main.py                 Application entry point and packaged self-test
├── engine/                 Cards, hands, rules, dealer distribution, exact EV, Monte Carlo
├── ui/                     PySide6 theme, pages, dialogs, state, compact window
├── database/               SQLite schema, records, statistics and CSV export
├── config/                 Paths and persistent settings
├── assets/                 Application icon and image
├── tests/                  Pytest suite
├── build.bat               Reproducible one-file and one-folder build
├── requirements.txt
├── README.md
└── PROJECT_STATUS.md
```

The `installer/` directory contains the Inno Setup script. The
`.github/workflows/` directory contains the Windows build and release workflows.
`assets/cards/` contains the 53 bundled SVG card assets, `tools/` contains the
asset generator and screenshot utility, and `docs/screenshots/` contains the
README images.

## Known limitations

- Split recommendations are modelled mathematically, but the manual table tracks
  one live player hand; it does not manage separate split hands interactively.
- The displayed SPLIT probability summary covers two hands and does not expand
  re-splits. Exact split EV does model the configured re-split limit.
- The Monte Carlo SPLIT simulation does not re-split. The exact engine is the
  reference for split EV.
- The UI is English-only and targets Windows.
- Real RADMIR rules and card generation are unverified assumptions; adjust the
  settings to match the table you are playing.
- Stage 1 has no screen capture, OCR, OpenCV or automatic card recognition.

## Stage 2

Stage 2 will add local screen capture, card recognition and integration with the
existing engine. See `PROJECT_STATUS.md` for the remaining work.
