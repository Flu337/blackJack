# Blackjack Assistant RADMIR RP

A local Windows desktop assistant for practising blackjack decisions: exact
probability calculations, mathematical recommendations, manual card entry,
local screen recognition, an offline recognition tester, history and
analytics, and a complete Russian/English interface.

> **Independent project.** This is not a RADMIR RP client, mod, overlay or
> automation tool. It does not read game memory, inject code or play for the
> user. Screen recognition processes pixels locally.

**Version:** 1.0.1 · **Platform:** Windows 10/11, 64-bit

[Download the latest release](https://github.com/Flu337/blackJack/releases/tag/v1.0.1)

![Blackjack table](docs/screenshots/table.png)

## Download

| Asset | Purpose |
| --- | --- |
| `BlackjackAssistant.exe` | Portable one-file build. No installation or Python required. |
| `BlackjackAssistant-Setup.exe` | Windows installer with Russian/English UI and Start-menu integration. |
| `BlackjackAssistant-Windows-x64.zip` | Portable one-folder build (`BlackjackAssistant.exe` plus runtime files). |
| `BlackjackAssistant-Source.zip` | Complete source, tests, build scripts and documentation. |
| `RELEASE_CHECKSUMS.txt` | SHA-256 checksums and byte sizes for the four release files. |

Windows SmartScreen may warn because the builds are not code-signed. Verify
that the file came from this repository before running it.

## Features

- **Model-exact EV and recommendations** for hit, stand, double, split and
  surrender, including soft/hard totals, naturals, dealer soft 17 rules, peek
  rules and configurable card probabilities. SPLIT probability summaries are
  explicitly approximate and are marked in the interface.
- **Player-first recommendations:** only the dealer upcard is used while the
  player is deciding. The hole/final dealer cards are used for settlement and
  history, not to peek at the hidden card.
- **Interactive SPLIT and DOUBLE:** split hands have independent cards, totals,
  stakes and recommendations. DOUBLE accepts exactly one card, doubles the hand
  stake and locks the hand; a dedicated opportunity panel shows probabilities,
  monetary EV and a **CONFIRM DOUBLE** button.
- **Manual card input** with rank buttons and optional suit selection.
- **Automatic recognition** from separate player/dealer screen regions using
  MSS, OpenCV and NumPy. Rank plus best-effort suit, confidence review,
  manual correction and duplicate-safe repeated captures.
- **Test Recognition** page: import PNG/JPG/JPEG screenshots, draw the two
  regions, inspect detected cards and confidence, correct them, review the
  engine result, then explicitly send the cards to the table.
- **Monte Carlo simulation** with cancellation, configurable sample counts and
  probability profiles.
- **Analytics and history** stored locally in SQLite, with CSV export.
- **Russian and English UI**, Russian by default, switchable without restart.
- **Compact always-on-top mode** for keeping the recommendation visible.
- **Bilingual installer** with language detection/manual selection and user
  data preserved during upgrades and uninstallation.

## Quick start

1. Download and run `BlackjackAssistant-Setup.exe`, or use the portable EXE.
2. On the **Table** page, choose the player or dealer hand and enter ranks.
   Suit selection is optional unless you are tracking card composition.
3. The recommendation, expected value and win/loss/push probabilities update
   immediately.
4. When DOUBLE is recommended, use **CONFIRM DOUBLE**: exactly one card is
   accepted and the hand then locks. Confirmed SPLIT creates separate hand
   panels that can be selected and played independently.
5. Choose **End round** to record the result in history. **Reset rounds** only
   clears the current session counter; **Clear history** is separate and
   confirmed.

See the [User Guide](docs/USER_GUIDE.md) for recognition setup, Test
Recognition, profiles and every session control.

## Recognition and privacy

Live screen capture never leaves the computer and does not interact with the
game. Recognition is heuristic: it depends on card artwork, scale, contrast
and window layout. Low-confidence cards are flagged for confirmation and can
always be corrected or replaced with manual input.

The **Test Recognition** page works entirely offline and includes a synthetic
example table. Test cards are not added to real game history unless you
explicitly transfer them to the table and later finish that round.

**Live RADMIR RP compatibility is UNVERIFIED.** The game was unavailable during
development. Recognition was validated with bundled SVG cards, synthetic
layouts, scaled/overlapping cards and the offline screenshot tester, not with
live RADMIR RP captures.

## Language and data

- Default language: Russian. Change it under **Settings → Language**; the
  choice applies immediately and persists.
- User data: `%LOCALAPPDATA%\BlackjackAssistant`
  - `settings.json` — preferences, rules, profiles, regions
  - `blackjack.db` — game history and statistics
  - `logs/`, `exports/` — optional local diagnostics and CSV exports
- Upgrades and uninstalls do not delete this folder. The first v1.0.1 launch
  backs up an existing database and applies the additive split-hand schema
  migration.
- Recognition assets are loaded through Unicode-safe file handling, so
  Cyrillic and other non-ASCII installation or workspace paths work.

## Build from source

Requirements: Windows 10/11 x64, Python 3.12, Inno Setup 6 for the installer.

```bat
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest -q
build_installer.bat
```

`build.bat` creates the one-file and one-folder builds; `build_installer.bat`
also compiles `dist\BlackjackAssistant-Setup.exe`. Release packaging and checks
are documented in [PROJECT_STATUS.md](PROJECT_STATUS.md) and the
[Test Report](docs/TEST_REPORT.md).

## Documentation

- [User Guide](docs/USER_GUIDE.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Test Report](docs/TEST_REPORT.md)
- [Project Status](PROJECT_STATUS.md)
- [Release Notes v1.0.1](docs/RELEASE_NOTES_v1.0.1.md)

## Known limitations

- Live RADMIR RP compatibility is unverified; use the offline tester first.
- Recognition is tuned for standard light-faced playing cards. Unusual card
  skins, heavy overlap, animation or very small cards can reduce confidence.
- Suit recognition is best-effort; rank recognition is the primary signal.
- SPLIT EV treats `max_splits` as round-wide split operations and chooses
  re-split only when beneficial. A post-split re-split EV uses the remaining
  round budget but does not jointly model future budget contention with other
  unfinished hands. Interactive play still enforces the configured total limit.
- Monte Carlo is disabled while a split/double round is tracked and still does
  not model re-splitting. The probability summary for a recommended SPLIT action
  is a two-hand, no-re-split approximation and is visibly marked as approximate
  in the table, compact overlay and offline Test Recognition summary.
- Server-side rules and the game's random generator cannot be verified from a
  desktop application.
- The executables are unsigned, so SmartScreen may show a warning.

## Tests

The v1.0.1 suite contains deterministic engine/probability tests, independent
mathematical checks, split/double state and UI tests, database migration tests,
localization checks, card-asset validation, Unicode-path recognition tests and
Qt UI regression tests. The last local run passed **286 tests**. Windows CI
also performs an in-place v1.0.0-to-v1.0.1 upgrade check. See
[docs/TEST_REPORT.md](docs/TEST_REPORT.md) for details.

## License and disclaimer

Use at your own risk. This assistant provides mathematical estimates, not
guaranteed outcomes. Gambling involves risk. Follow the rules of the platform
you use and applicable law.
