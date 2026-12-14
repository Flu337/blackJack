# Blackjack Assistant RADMIR RP

A local Windows desktop assistant for blackjack hands in the RADMIR RP
independent-draw card model. Stage 2 adds fully local screen recognition and a
complete Russian/English interface while keeping manual card entry available.

**Local only.** Recognition uses OpenCV, MSS and NumPy to read pixels from a
screen region selected by the user. The application does not read game memory,
inject code, automate gameplay, contact a game server or send screenshots
anywhere. It is an offline calculator and record keeper, not a bot.

---

## Screenshots

![Blackjack table](docs/screenshots/table.png)

![Compact mode](docs/screenshots/compact.png)

![Analytics](docs/screenshots/analytics.png)

## Stage 2 features

### Automatic card recognition

- Select separate screen regions for the player and dealer card rows.
- Capture the game screen on demand or with an optional auto-scan timer.
- Detect visible card faces locally with OpenCV contours.
- Recognize ranks `A`, `2`-`10`, `J`, `Q`, `K` with a confidence score.
- Review every detection before it reaches the table.
- Correct any rank with a dropdown, including uncertain results.
- Confirm uncertain cards explicitly; low-confidence cards are not auto-applied.
- Duplicate-safe repeated captures: the same visual slot is updated instead of
  adding the same physical card again.
- Reset recognition tracking when a new round starts.
- Rank recognition only; suits are visual and are assigned automatically. Suits
  never affect blackjack mathematics.

### Integration with the existing engine

Recognized cards feed the same `GameState` and exact engine used by manual input.
Recognition does not duplicate any mathematical logic. Player/dealer totals, bust
probability, win/loss/push probabilities, action EVs and the recommended action
update immediately after recognition is applied.

Manual entry remains a complete alternative: every card can still be entered by
hand, and manual corrections are always possible.

### Russian and English interface

- Russian is the default language.
- English and Russian can be switched in **Settings → Language** without a restart.
- The selected language is saved in `settings.json` and restored on the next run.
- Menus, pages, buttons, tooltips, dialogs, notifications, errors, tables and
  charts are translated through centralized JSON catalogs in `i18n/locales/`.
- Technical blackjack terms remain recognizable: **HIT**, **STAND**, **DOUBLE**,
  **SPLIT**, **SURRENDER**, **BJ**, **DAS**, **S17/H17**. Russian descriptions and
  explanations accompany them where useful.
- Segoe UI with Cyrillic-capable fallbacks is used at runtime.
- Qt's own standard dialog buttons follow the selected language where translation
  files are available.

### Bilingual Windows installer

- Inno Setup installer with English and Russian languages.
- Automatic UI-language detection with a manual language selection dialog.
- Remembers the previously selected installer language.
- Installation, upgrade and uninstallation messages are localized.
- User settings and game history live in `%LOCALAPPDATA%\BlackjackAssistant` and
  are preserved during upgrades and uninstallation.

## Existing features preserved from Stage 1

- Local SVG playing cards for all 52 rank/suit combinations.
- Manual player and dealer card entry (`2`-`10`, `J`, `Q`, `K`, `A`).
- Player/dealer input target, undo, clear, bet, new round and end round.
- Automatic hard/soft totals, ace handling and blackjack detection.
- Exact dealer outcome distribution, including 17-21, bust and natural blackjack.
- Exact EV for HIT, STAND, DOUBLE, SPLIT and SURRENDER.
- Recommendation with EV, win/loss/push, bust probability and explanation.
- Dealer-peek conditioning with renormalization.
- Monte Carlo simulation at 10K, 50K, 100K, 250K, 500K and 1M samples, with
  worker thread, progress and cancellation.
- SQLite round history, CSV export, analytics and historical trends.
- Configurable rules and editable probability profiles.
- Compact always-on-top overlay with opacity control and system tray.
- All data stored locally under `%LOCALAPPDATA%\BlackjackAssistant`.

## Requirements

- Windows 10 or Windows 11, 64-bit.
- Python 3.12+ only for running from source or rebuilding.
- The packaged EXE does not require Python on the target PC.

Pinned dependencies (`requirements.txt`):

- PySide6 6.12.1
- NumPy 2.5.4
- opencv-python-headless 4.13.0.92
- MSS 10.2.0
- PyInstaller 6.22.3 (build only)
- Pytest 9.2.0 (tests only)

## Run from source

```bat
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python main.py
```

Run the tests:

```bat
python -m pytest -q
```

Run a packaged-style self-test (engine, settings, database, recognition imports,
UI):

```bat
python main.py --selftest
```

## Using card recognition

1. Open **Recognition** (`Ctrl+2`).
2. Under **Player region**, click **Select region** and drag a rectangle around
   the player card area in the game window.
3. Repeat for the **Dealer region**.
4. Click **Capture game screen** (`Capture player` / `Capture dealer` also work).
5. Review the detected cards and confidence values.
6. Correct any rank with the **Rank** dropdown. Low-confidence cards are marked
   **needs confirmation** and are not applied automatically.
7. Click **Apply to table**. Confident cards are added once; repeated captures
   update existing slots instead of duplicating cards.
8. Optional: enable **Auto-scan while playing** and choose a scan interval. It
   only captures and recognizes pixels; it never clicks or plays the game.

The region overlay covers the full virtual desktop and supports multiple
monitors and DPI scaling. Recognition settings and regions are saved in
`settings.json`. If card rendering, scale or theme changes, reselect the regions
or adjust the confidence threshold.

Manual entry remains available on the **Table** page at all times.

## Using the table manually

1. Enter the dealer upcard first.
2. Enter the player's cards. Use the Player/Dealer toggle to switch hands.
3. The recommendation, action EVs, probabilities and dealer distribution update
   immediately.
4. Click the action actually taken. It is recorded with the round but does not
   change the entered cards.
5. Use **Monte Carlo** to compare a sampled estimate with the exact EV.
6. Click **End round** to record the result. If the dealer hand is complete, the
   result is detected; otherwise choose the observed outcome.
7. Review rounds in **History** and aggregate results in **Analytics**.

Keyboard shortcuts:

- `Ctrl+1` — Table
- `Ctrl+2` — Recognition
- `Ctrl+3` — Analytics
- `Ctrl+4` — History
- `Ctrl+5` — Settings
- `Ctrl+M` — toggle compact window
- `Ctrl+Z` — undo the last entered card

## Build the EXE

```bat
build.bat
```

Outputs:

- `dist\BlackjackAssistant.exe` — portable one-file build.
- `dist\BlackjackAssistantOnedir\BlackjackAssistantOnedir.exe` — one-folder
  launcher used as the installer source.

Equivalent manual command:

```bat
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
    --name BlackjackAssistant --icon assets\app.ico ^
    --add-data "assets;assets" ^
    --add-data "i18n;i18n" ^
    --hidden-import mss ^
    --hidden-import cv2 ^
    main.py
```

The executables are unsigned. Windows SmartScreen may warn on first launch; this
project has no code-signing certificate.

## Windows installer

Install Inno Setup 6 on the build machine, then run:

```bat
build_installer.bat
```

Outputs:

- `dist\BlackjackAssistant.exe` — portable one-file build.
- `dist\BlackjackAssistant-Setup.exe` — bilingual Windows installer.

The installer selects the language from the Windows UI language and shows a
language dialog. Silent installs can force a language:

```bat
BlackjackAssistant-Setup.exe /VERYSILENT /CURRENTUSER /LANG=russian /DIR="C:\Apps\BlackjackAssistant"
BlackjackAssistant-Setup.exe /VERYSILENT /CURRENTUSER /LANG=english /DIR="C:\Apps\BlackjackAssistant"
```

A stable Inno Setup `AppId` provides upgrade-in-place behavior. Settings, the
SQLite database, logs and exports under `%LOCALAPPDATA%\BlackjackAssistant` are
never deleted by upgrade or uninstall.

## Card-generation model

The default profile treats every rank as equally likely:

| Group | Probability |
|---|---:|
| A, 2, 3, 4, 5, 6, 7, 8, 9 | 1/13 each |
| 10, J, Q, K combined | 4/13 |

Each draw is independent. Previously seen cards are not removed and no
card-counting or remaining-deck adjustment is performed. Users can edit the 13
per-rank weights and save named profiles; weights are normalized to 100%.

## Configurable rules

Defaults:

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

```text
%LOCALAPPDATA%\BlackjackAssistant\
  blackjack.db       SQLite database
  settings.json      rules, profiles, language, recognition regions, preferences
  logs\app.log       rotating application log
  exports\           default CSV export folder
```

Set `BLACKJACK_ASSISTANT_DATA_DIR` to use another folder, for example for testing
or a portable setup.

## Tests

Current result for this build: **190 passed**.

Coverage includes card values, aces, soft/hard totals, blackjack, busts,
probability profiles, exact EV, dealer-peek conditioning, recommendations,
Monte Carlo agreement and cancellation, database persistence, CSV export,
analytics, settings round-trips, rank recognition, multi-card recognition,
confidence/uncertain handling, region parsing, duplicate-safe repeated captures,
manual correction, recognition-to-engine integration, manual input, Russian/English
switching, plural forms, translation-key parity, language persistence and the
compact window.

The packaged EXE additionally supports `--selftest`, which imports and exercises
the engine, settings, database, recognition modules and UI in an offscreen
temporary data directory.

## Project layout

```text
.
├── main.py                 Entry point and packaged self-test
├── engine/                 Cards, hands, rules, dealer distribution, exact EV, Monte Carlo
├── recognition/            Local capture, card detection, rank recognition, duplicate-safe sync
├── i18n/                   Translator core and ru/en JSON catalogs
├── ui/                     PySide6 pages, dialogs, state, recognition page, compact window
├── database/               SQLite schema, records, statistics and CSV export
├── config/                 Paths and persistent settings
├── installer/              Bilingual Inno Setup script
├── assets/                 Application icon and bundled SVG card deck
├── tests/                  Pytest suite
├── build.bat               One-file and one-folder build
├── build_installer.bat     Build plus Inno Setup compilation
├── requirements.txt
├── README.md
└── PROJECT_STATUS.md
```

## Known limitations

- Recognition is heuristic and template-based. It depends on the game's card
  design, scale and rendering; reselect regions or adjust the confidence
  threshold if detection accuracy drops.
- Only ranks are recognized. Suits are assigned automatically and are visual
  only.
- Split recommendations are modelled mathematically, but the manual table tracks
  one live player hand; it does not manage separate split hands interactively.
- The displayed SPLIT probability summary covers two hands and does not expand
  re-splits. Exact split EV does model the configured re-split limit.
- Monte Carlo SPLIT simulation does not re-split; exact EV is the reference.
- Real RADMIR rules and card generation are unverified assumptions.
- The executables and installer are unsigned.

## Release assets

GitHub release `v0.2.0` publishes:

- `BlackjackAssistant.exe` — portable one-file build.
- `BlackjackAssistant-Setup.exe` — bilingual Windows installer.
- `BlackjackAssistant-Source.zip` — complete Stage 2 source.

See `PROJECT_STATUS.md` for verification details and build sizes.
