# Project Status — Blackjack Assistant RADMIR RP

**Version:** 1.0.1 (release candidate; not yet published) · **Branch:** `feature/split-double-fix` (PR #1; not merged) · **Platform:** Windows 10/11 x64

**Status:** Release candidate prepared. Windows CI and local validation cover the release;
the pull request is open and v1.0.1 is not yet tagged or published.

## 1. Release summary

Version 1.0.1 is a focused feature and correctness update. It preserves the
existing engine, independent card-generation model, recognition, history,
analytics, bilingual UI, compact mode, installer and v1.0.0 release assets.

The update adds:

- independent interactive SPLIT hands with separate cards, totals, stakes,
  active-hand selection and recommendations;
- corrected SPLIT EV with an optional re-split decision and a true round-wide
  `max_splits` limit;
- functional Hustle Online DOUBLE play with explicit pending/complete states,
  a one-card limit, automatic locking and doubled-stake settlement;
- a DOUBLE opportunity panel with win/loss/push/bust probabilities, monetary EV,
  doubled-stake information and a functional **CONFIRM DOUBLE** button;
- additive SQLite schema v2 history with a pre-migration local backup;
- Unicode-safe Windows card-image loading and Cyrillic-path regression coverage;
- a Windows CI in-place upgrade test from v1.0.0 with isolated test settings,
  probability profiles and SQLite history.

## 2. Release checklist

| Item | State |
| --- | --- |
| v1.0.0 functionality preserved | Complete |
| SPLIT EV, optional re-split and round-wide split limit | Complete |
| Independent split-hand state, recommendations and active selection | Complete |
| DOUBLE one-card lock, stakes and explicit states | Complete |
| DOUBLE opportunity panel and confirmation button | Complete |
| SPLIT probability summaries visibly marked approximate | Complete |
| Additive SQLite schema v2 migration and backup | Complete |
| Unicode-safe recognition asset loading | Complete |
| Russian and English localization parity | Complete |
| Automated test suite | 286 passed locally; Windows CI runs the same suite |
| Windows CI installer and portable checks | Automated in the Windows workflow |
| Installer language selection (English and Russian) | Automated in the Windows workflow |
| In-place upgrade from v1.0.0 | Automated in the Windows workflow using an isolated runner fixture |
| v1.0.1 GitHub release | **Not created — awaiting approval** |
| v1.0.0 release and assets | Preserved |

## 3. Test evidence

Local command:

```text
.venv\Scripts\python.exe -m pytest -q
286 passed
```

Windows CI runs the same suite under Python 3.12 with PyInstaller, checks the
application self-test, tests the packaged EXEs and portable ZIP, installs and
uninstalls the real Inno Setup installer in English and Russian, and performs
the v1.0.0 in-place upgrade verification.

Coverage includes:

- card, hand, ace and natural-blackjack rules;
- exact dealer distributions for S17/H17 and upcards 6, 10, Ace;
- hit/stand/double/split/surrender EV and recommendations;
- split EV under a true round-wide split-operation limit and optional re-split;
- independent split hands, active-hand selection, one-card DOUBLE locking and
  DAS restrictions;
- DOUBLE win/loss/push/bust probabilities and doubled-stake accounting;
- approximate SPLIT probability summaries flagged in the engine and visibly
  marked in the table, compact overlay and offline Test Recognition summary;
- installer language selection, registered language and localized shortcuts for
  English and Russian;
- dealer hidden-card isolation in shared UI state and Monte Carlo;
- settled outcomes using the complete dealer hand;
- session controls, undo, restart persistence and Clear History isolation;
- SQLite v1-to-v2 migration, backup creation and historical-row preservation;
- recognition of all 52 bundled card identities, including a Cyrillic asset path;
- offline PNG/JPG/JPEG import, saved regions and explicit transfer;
- Russian/English key parity, pluralization and live language switching;
- UI regression checks for all six pages.

Full details: [docs/TEST_REPORT.md](docs/TEST_REPORT.md).

## 4. Build artifacts

Built in the Windows GitHub Actions workflow using PyInstaller 6.22.3 and
Inno Setup 6:

| File | Description |
| --- | --- |
| `BlackjackAssistant.exe` | Portable one-file executable, versioned 1.0.1 |
| `BlackjackAssistant-Setup.exe` | Bilingual Windows installer, versioned 1.0.1 |
| `BlackjackAssistant-Windows-x64.zip` | Portable one-folder distribution |
| `BlackjackAssistant-Source.zip` | Complete source and documentation |
| `RELEASE_CHECKSUMS.txt` | SHA-256 values and byte sizes for the four files above |

The application version, executable version resource, installer metadata,
source archive version and release notes are aligned to 1.0.1. Final artifact
hashes are recorded by the CI packaging step and will be published with the
release only after approval.

## 5. Upgrade behavior

- Installer upgrades detect the existing installation through the stable AppId.
- Existing `%LOCALAPPDATA%\BlackjackAssistant` settings, profiles and SQLite
  history are preserved.
- The first v1.0.1 launch creates a local `blackjack.db.pre-v2-*.bak` backup
  before applying the additive v1-to-v2 schema migration.
- Legacy history rows are retained with their original fields; new per-hand
  split snapshots are stored separately.
- The Windows CI upgrade test uses an isolated runner data directory and never
  reads or writes a real user's local database.
- Uninstall removes program files but leaves the user-data directory intact.

## 6. Data and security

- Core features require no internet connection.
- All image processing is local (MSS, OpenCV, NumPy).
- SQLite and settings live under `%LOCALAPPDATA%\BlackjackAssistant`.
- No game memory reads, code injection, input automation or network upload.
- No databases, credentials or personal data are committed to the repository.
- Installer and uninstaller never delete the user data directory.
- OpenCV asset reading is Unicode-safe through Python file I/O and in-memory
  decoding.

## 7. Known limitations

1. Live RADMIR RP compatibility is unverified. The game was unavailable during
   development; recognition was tested with bundled cards, synthetic layouts,
   the offline screenshot tester and a Cyrillic asset path.
2. Recognition depends on card artwork, scale, contrast and overlap. Low
   confidence requires confirmation, and suit recognition remains best-effort.
3. Monte Carlo is disabled while a split/double round is tracked and still does
   not model re-splitting.
4. The aggregate SPLIT probability summary uses a two-hand, no-re-split
   approximation and is visibly marked as approximate; per-hand post-split
   recommendations use the split context and SPLIT EV applies configured rules.
5. Re-split EV uses the remaining round-wide split budget but does not jointly
   model future budget contention with other unfinished hands. Interactive play
   still enforces the total split limit.
6. RADMIR's server-side rules and random generator cannot be verified from a
   desktop application. "Independent generation" refers to the application's own
   model.
7. The executables are unsigned; Windows SmartScreen may warn.

## 8. Release history

| Version | State |
| --- | --- |
| v0.1.0 | Preserved |
| v0.1.1 | Preserved |
| v0.2.0 | Preserved |
| v1.0.0 | Published stable release; preserved |
| v1.0.1 | Release candidate prepared; awaiting approval |

Repository: <https://github.com/Flu337/blackJack>

Pull request: <https://github.com/Flu337/blackJack/pull/1>

Previous stable release: <https://github.com/Flu337/blackJack/releases/tag/v1.0.0>
