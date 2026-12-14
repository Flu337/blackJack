# PROJECT STATUS — Blackjack Assistant RADMIR RP

**Version:** 0.2.0  
**Stage:** 2 — automatic local card recognition and bilingual interface  
**Status:** Implemented, tested, packaged and installer-verified  
**Date:** 2026-12-14  
**Target:** Windows 10/11, 64-bit  
**Repository:** https://github.com/Flu337/blackJack  
**Release:** https://github.com/Flu337/blackJack/releases/tag/v0.2.0

---

## 1. Stage 2 scope

Stage 2 adds two major capabilities without rebuilding or replacing the Stage 1
mathematics:

1. **Local automatic card recognition** using OpenCV, MSS and NumPy, with
   user-selected player/dealer regions, confidence scores, manual correction,
   confirmation of uncertain results and duplicate-safe repeated captures.
2. **Complete Russian/English localization** with Russian as the default,
   live switching, persistence and a bilingual Inno Setup installer.

Manual card entry, the exact engine, Monte Carlo, history, analytics, compact
mode and all Stage 1 functionality remain available.

Recognition is strictly local. The application never reads game memory, injects
code, automates game actions, or sends screen data over a network.

## 2. Implemented features

### 2.1 Automatic recognition

- [x] Separate player and dealer capture regions.
- [x] Full-virtual-desktop region selector with DPI and multi-monitor scaling.
- [x] Screen capture through MSS, returned as NumPy BGR arrays.
- [x] Card-face detection through OpenCV white-region masks and contour filtering.
- [x] Left-to-right card ordering and slot assignment.
- [x] Rank recognition for `A`, `2`-`10`, `J`, `Q`, `K`.
- [x] Confidence score per detected card and a configurable confidence threshold.
- [x] Uncertain results are flagged and require confirmation before applying.
- [x] Per-card rank dropdown for manual correction, including before applying.
- [x] Duplicate-safe repeated captures: existing visual slots are updated rather
  than appended again.
- [x] Capture player, capture dealer, or capture both regions.
- [x] Optional auto-scan with a configurable interval.
- [x] Recognition tracking reset when the round changes.
- [x] Preview image of the last captured region.
- [x] All processing stays on the local machine.

### 2.2 Engine integration

- [x] Recognized cards are written through the existing `GameState`.
- [x] Player and dealer totals update automatically.
- [x] Bust probability updates automatically.
- [x] Win/loss/push probabilities update automatically.
- [x] Recommended action and action EVs update automatically.
- [x] No mathematical logic is duplicated in the recognition layer.
- [x] Manual card entry remains fully functional as an alternative.
- [x] Manual corrections and recognition can be mixed freely.

### 2.3 Localization

- [x] Russian is the default language.
- [x] English is available from **Settings → Language**.
- [x] Switching applies immediately without restarting.
- [x] The selected language is persisted in `settings.json`.
- [x] Centralized JSON catalogs: `i18n/locales/ru.json`, `i18n/locales/en.json`.
- [x] All pages, menus, buttons, tooltips, notifications, dialogs, errors, tables
  and chart labels use translation keys.
- [x] Recognition screens are fully bilingual.
- [x] Cyrillic and Latin text render correctly with Segoe UI and fallback fonts.
- [x] Qt standard dialog buttons follow the language where Qt translation files
  are available.
- [x] Technical terms remain recognizable: HIT, STAND, DOUBLE, SPLIT, SURRENDER,
  BJ, DAS, S17/H17, with Russian explanations where appropriate.
- [x] Russian plural forms for cards, rounds and confirmations.
- [x] Translation-key parity and key-coverage tests.

### 2.4 Bilingual installer

- [x] Inno Setup 6 English and Russian language entries.
- [x] Automatic Windows UI-language detection.
- [x] Manual language-selection dialog.
- [x] Previous installer language remembered.
- [x] Localized welcome, installation and uninstallation messages.
- [x] Localized uninstall shortcut via `{cm:UninstallProgram,...}`.
- [x] Stable `AppId` for upgrade-in-place.
- [x] User data under `%LOCALAPPDATA%\BlackjackAssistant` excluded from
  installation and deletion.
- [x] Silent install language override with `/LANG=russian` or `/LANG=english`.

### 2.5 Preserved Stage 1 features

- [x] Manual player/dealer card entry and target switching.
- [x] Undo, clear, bet, new round and end round.
- [x] Hard/soft totals, aces and blackjack/bust detection.
- [x] Exact dealer distribution including 17-21, bust and natural blackjack.
- [x] Exact EV for HIT, STAND, DOUBLE, SPLIT and SURRENDER.
- [x] Rule-gated action availability and recommendation by highest EV.
- [x] Dealer-peek conditioning and renormalization.
- [x] Win/loss/push and bust probabilities.
- [x] Monte Carlo simulation with progress and cancellation.
- [x] SQLite history, CSV export, analytics and daily trends.
- [x] Configurable rules and probability profiles.
- [x] Compact always-on-top overlay, opacity, tray and minimize-to-tray.
- [x] Local-only storage and no network access.

## 3. Architecture

```text
main.py                        Entry point, logging, self-test, font setup
│
├── engine/                    Unchanged exact mathematics
│   ├── cards.py               Ranks, suits, Card
│   ├── hand.py                Totals, aces, soft/hard values, blackjack
│   ├── profile.py             Normalized probability profiles
│   ├── rules.py               Configurable table rules
│   ├── dealer.py              Exact dealer final-hand distribution
│   ├── ev.py                  Exact EV, analysis, settlement, recommendation
│   ├── simulator.py           Vectorized Monte Carlo and cancellation
│   └── analysis.py            Public engine re-exports
│
├── recognition/
│   ├── regions.py             CaptureRegion, monitor/virtual-screen helpers
│   ├── capture.py             MSS screen capture (lazy import)
│   ├── detector.py            OpenCV card detection and rank recognition
│   └── sync.py                RecognitionSession, SyncPlan, duplicate-safe slots
│
├── i18n/
│   ├── __init__.py            Translator, t(), nt(), language signal
│   └── locales/
│       ├── ru.json            Russian catalog
│       └── en.json            English catalog
│
├── ui/
│   ├── main_window.py         Shell, five pages, tray, language retranslation
│   ├── table_page.py          Manual entry and recommendation display
│   ├── recognition_page.py    Regions, capture, confidence review, apply
│   ├── region_selector.py     Fullscreen drag-rectangle overlay
│   ├── analytics_page.py      KPI dashboard, distributions, trends
│   ├── history_page.py        Saved rounds and CSV export
│   ├── settings_page.py       Rules, profiles, recognition, language, paths
│   ├── compact_window.py      Always-on-top overlay
│   ├── mc_dialog.py           Monte Carlo worker and dialog
│   ├── state.py               Shared game state and round recording
│   ├── dialogs.py             End-round result dialog
│   ├── widgets.py             Painted cards, tiles, bars, charts
│   ├── formatting.py          Localized hand/rules/explanation formatting
│   ├── localized.py           Live-retranslation widget registry
│   ├── qt_translations.py     Qt standard-dialog translations
│   ├── theme.py               Dark palette and stylesheet
│   └── icon.py                Fallback painted icon
│
├── database/db.py             SQLite persistence, stats, trends, CSV
├── config/
│   ├── paths.py               Directories and version constants
│   └── settings.py            AppSettings v2 and atomic SettingsStore
│
├── installer/BlackjackAssistant.iss   Bilingual Inno Setup script
├── assets/                    Icon and 53 local SVG card assets
├── tests/                     Pytest suite
├── build.bat                  One-file and one-folder build
├── build_installer.bat        Build plus installer compilation
└── .github/workflows/         Windows build and release automation
```

The engine remains GUI-independent and is still tested without a QApplication.
Recognition produces ranks only and hands them to `GameState`; all probabilities
and recommendations are calculated by the existing engine.

## 4. Recognition pipeline

1. **Region selection.** `RegionSelectionOverlay` captures the virtual desktop,
   displays it, and lets the user drag a rectangle. Logical Qt coordinates are
   converted to physical screen pixels. Player and dealer regions are stored
   separately in `settings.json`.
2. **Capture.** `capture_region()` uses MSS to obtain a BGR NumPy array for the
   selected region.
3. **Card detection.** `CardRecognizer` builds a bright, low-saturation mask,
   applies morphological cleanup, finds contours, filters by area and portrait
   aspect ratio, and sorts card faces left to right.
4. **Rank recognition.** The top-left corner glyph is extracted, binarized and
   compared with generated templates for the 13 ranks. The best normalized
   correlation is the confidence; the margin over the runner-up is also checked.
5. **Review.** The recognition page shows every slot, its rank, confidence and
   status. Low-confidence detections are marked as requiring confirmation.
6. **Manual correction.** The rank dropdown changes the proposed rank before or
   after applying.
7. **Duplicate-safe sync.** `RecognitionSession` aligns detections by visual slot.
   A repeated capture updates the existing slot. Only genuinely new slots are
   appended. Uncertain cards remain pending until confirmed.
8. **Engine update.** Applied ranks call `GameState.add_card_to()` or
   `replace_card()`. The table, compact window and analysis refresh through the
   normal state signals.

Threshold, auto-scan, interval and both regions are editable in Settings and on
the Recognition page, and are persisted.

## 5. Dependencies

Runtime:

| Package | Version |
|---|---|
| Python | 3.12.10 (development/build environment) |
| PySide6 | 6.12.1 |
| NumPy | 2.5.4 |
| opencv-python-headless | 4.13.0.92 |
| MSS | 10.2.0 |

Development/build:

| Package | Version |
|---|---|
| PyInstaller | 6.22.3 |
| Pytest | 9.2.0 |

`requirements.txt` pins all versions. OpenCV and MSS are imported lazily so the
engine and non-recognition UI can still load if screen capture is unavailable.

## 6. Tests and verification

### Automated suite

Command:

```bat
python -m pytest -q
```

Result:

```text
190 passed in 3.34s
```

New Stage 2 coverage:

- Synthetic card images for all 13 ranks.
- Multi-card detection and ordering.
- Confidence and uncertain-result behavior.
- CaptureRegion serialization and intersection.
- Duplicate-safe repeated capture sync.
- Manual rank correction.
- Recognition generation reset.
- Recognition-to-engine integration and probabilities.
- Manual input still works alongside recognition.
- Russian/English switching and persistence.
- Plural forms and translation-key parity/coverage.
- Compact window labels in both languages.

Existing Stage 1 coverage remains:

- Card values, aces, hard/soft totals, blackjack and busts.
- Profile normalization and custom weights.
- Dealer distribution and peek conditioning.
- Exact EV, recommendations, rule gating and natural payouts.
- Monte Carlo agreement, reproducibility, progress and cancellation.
- SQLite add/fetch/stats/frequency/trend/export/deletion.
- Settings round-trip, validation and corruption handling.

### Packaged verification

Both packaged executables ran successfully from a different working directory:

```text
dist\BlackjackAssistant.exe                              --selftest -> exit 0
dist\BlackjackAssistantOnedir\BlackjackAssistantOnedir.exe --selftest -> exit 0
```

Source self-test output:

```text
SELFTEST OK: engine, settings, database, recognition, ui
```

The self-test now also imports OpenCV and MSS, validates a capture region and
initializes the rank recognizer, so the packaged build is verified to contain the
recognition stack.

### Language verification

An offscreen UI smoke test switched the interface through:

```text
ru -> en -> ru
```

No missing visible translation keys were reported. The language choice is saved
and restored by `SettingsStore`.

### Installer verification

`dist\BlackjackAssistant-Setup.exe` was compiled with Inno Setup 6 from the
PyInstaller one-folder bundle and tested in temporary per-user directories:

```text
Russian silent install (/LANG=russian)       -> exit 0
Installed BlackjackAssistant.exe --selftest  -> exit 0
Russian silent uninstall                     -> exit 0
Install directory removed                    -> true
%LOCALAPPDATA% marker preserved              -> true
English silent install (/LANG=english)       -> exit 0
English silent uninstall                     -> exit 0
English install directory removed            -> true
```

The installer uses `LanguageDetectionMethod=uilanguage`,
`ShowLanguageDialog=yes` and `UsePreviousLanguage=yes`. Silent commands can force
either language.

## 7. Build artifacts

Built locally on Windows 11 with Python 3.12.10, PyInstaller 6.22.3 and Inno
Setup 6.

| Artifact | Path | Size |
|---|---|---:|
| Portable one-file EXE | `dist\BlackjackAssistant.exe` | 97,972,384 bytes (93.4 MiB) |
| One-folder launcher | `dist\BlackjackAssistantOnedir\BlackjackAssistantOnedir.exe` | 4,812,738 bytes |
| One-folder distribution | `dist\BlackjackAssistantOnedir\` | 254,057,093 bytes (242.3 MiB) |
| Windows installer | `dist\BlackjackAssistant-Setup.exe` | 68,134,584 bytes (65.0 MiB) |
| Source archive | `dist\BlackjackAssistant-Source.zip` | see release assets |

Packaging includes:

- `--windowed` (no console window).
- Application icon from `assets\app.ico`.
- `--add-data "assets;assets"` for the local card deck and icon.
- `--add-data "i18n;i18n"` for both JSON language catalogs.
- `--hidden-import mss` and `--hidden-import cv2` for screen capture and vision.
- PyInstaller's embedded Python runtime; no Python installation is needed on the
  target computer.

The installer source is the one-folder output. The installed launcher is named
`BlackjackAssistant.exe`; the one-folder directory retains
`BlackjackAssistantOnedir.exe` for direct portable use.

## 8. Data and privacy

```text
%LOCALAPPDATA%\BlackjackAssistant\
  blackjack.db       SQLite history
  settings.json      rules, profiles, language, regions, preferences
  logs\app.log       rotating log
  exports\           CSV exports
```

- No network requests are made by the application.
- No game process is opened, attached to or inspected.
- No code is injected into the game.
- No keystrokes, clicks or game actions are automated.
- Only the screen pixels inside the user-selected regions are captured.
- Recognition runs in-process with OpenCV, MSS and NumPy.
- `BLACKJACK_ASSISTANT_DATA_DIR` can relocate all user data for testing or a
  portable setup.

## 9. Known issues and limitations

1. **Recognition is heuristic.** It depends on the game's card design, scale,
   anti-aliasing and background. Reselect regions or adjust the confidence
   threshold if accuracy drops.
2. **Ranks only.** Suits are assigned automatically and do not affect any
   probability or recommendation.
3. **Split hands are not tracked interactively.** The table records one live
   player hand. SPLIT EV is calculated and recommended, but separate split-hand
   panels are not created.
4. **SPLIT probability summary covers two hands.** Re-splits are included in
   exact split EV but not expanded in the displayed two-hand summary.
5. **Monte Carlo SPLIT does not re-split.** Exact EV is the reference.
6. **Rules are user assumptions.** RADMIR's real rules and generator are not
   verified; incorrect rules produce incorrect recommendations.
7. **Unsigned executables and installer.** Windows SmartScreen may warn on first
   launch; there is no code-signing certificate.
8. **Qt standard buttons** are localized where the packaged Qt translation files
   are available; custom application text is always translated from the JSON
   catalogs.

## 10. Build and release checklist

- [x] Stage 1 functionality preserved.
- [x] Local OpenCV/MSS/NumPy recognition implemented.
- [x] Player and dealer regions and confidence review implemented.
- [x] Manual correction and uncertain confirmation implemented.
- [x] Duplicate-safe repeated captures implemented.
- [x] Recognition integrated with `GameState` and the exact engine.
- [x] Manual input preserved.
- [x] Russian and English catalogs and live switching implemented.
- [x] Language persistence implemented.
- [x] Bilingual Inno Setup installer implemented.
- [x] Settings and history preserved on upgrade/uninstall.
- [x] 190 automated tests passing.
- [x] Portable EXE built and self-tested.
- [x] One-folder bundle built and self-tested.
- [x] Installer built and tested in Russian and English.
- [x] README and PROJECT_STATUS updated.
- [x] Source ZIP built.
- [x] Changes committed and pushed to `origin/main`.
- [x] GitHub release `v0.2.0` published with all three assets.

Release: https://github.com/Flu337/blackJack/releases/tag/v0.2.0

The remaining release steps are performed from the repository with Git and the
GitHub CLI or the GitHub web interface. No force push is used.
