# Project Status — Blackjack Assistant RADMIR RP

**Version:** 1.0.0 (Stage 3 production release)
**Branch:** `main`
**Platform:** Windows 10/11 x64
**Status:** Implementation and automated validation complete; release packaging and publication tracked below.

## 1. Release summary

Stage 3 audits and hardens the Stage 1/2 application without rebuilding it.
The exact probability engine, manual card input, local recognition, history,
analytics, bilingual UI, compact mode and installer are preserved.

The release adds:

- independent mathematical validation tests, including dealer hidden-card
  separation;
- a separate, fully offline **Test Recognition** workflow;
- suit recognition and confidence review for both live and test recognition;
- duplicate-safe repeated capture and correction paths;
- responsive UI fixes for the table, history and six-page navigation;
- Reset Rounds, isolated from history deletion;
- a Russian/English user manual, troubleshooting guide and test report;
- production Windows packaging for one-file, one-folder and installed use.

## 2. Release checklist

| Item | State |
| --- | --- |
| Stage 1/2 functionality preserved | Complete |
| Full project audit and fixes | Complete |
| Exact engine independently validated | Complete |
| Dealer upcard/final hand separated | Complete |
| Manual input and suit selection | Complete |
| 52 card faces and card back bundled | Complete |
| Live screen recognition with confidence/correction | Complete |
| Offline Test Recognition with image import | Complete |
| Example screenshot/layout included | Complete |
| Russian and English localization, 480 keys each | Complete |
| Russian default and persistent live switching | Complete |
| Reset Rounds independent of Clear History | Complete |
| Analytics, history and SQLite persistence | Complete |
| Compact always-on-top mode | Complete |
| One-file portable build | Complete |
| One-folder portable build | Complete |
| Bilingual installer and uninstaller | Complete |
| Fresh install / upgrade / uninstall verification | Complete |
| Automated test suite | 233 passed |
| Live RADMIR RP testing | **UNVERIFIED — game unavailable** |
| v1.0.0 GitHub release and assets | Packaging verified; publication pending |

## 3. Test evidence

Local command:

```text
.venv\Scripts\python.exe -m pytest -q
233 passed in 26.09s
```

Coverage includes:

- card, hand, ace and natural-blackjack rules;
- exact dealer distributions for S17/H17 and upcards 6, 10, Ace;
- hit/stand/double/split/surrender EV and recommendations;
- dealer hidden-card isolation in shared UI state and Monte Carlo;
- settled outcomes using the complete dealer hand;
- probability validity and win/loss/push totals;
- custom probability profiles and independent generation;
- session controls, undo, restart persistence and Clear History isolation;
- recognition of all 52 bundled card identities, scales, overlap,
  low-confidence cards, corrections and repeated captures;
- offline PNG/JPG/JPEG import, saved regions, explicit transfer and no
  automatic history write;
- Russian/English key parity, pluralization and live language switch;
- UI regression checks for all six pages.

Full details: [docs/TEST_REPORT.md](docs/TEST_REPORT.md).

## 4. Build artifacts

Generated locally with PyInstaller 6.22.3 and Inno Setup 6 on Windows:

| File | Description |
| --- | --- |
| `dist\BlackjackAssistant.exe` | Portable one-file executable |
| `dist\BlackjackAssistant-Setup.exe` | Bilingual Windows installer |
| `dist\BlackjackAssistant-Windows-x64.zip` | Portable one-folder distribution |
| `dist\BlackjackAssistant-Source.zip` | Complete source and documentation |

All packaged executables are checked with `--selftest`. The final file sizes
and SHA-256 hashes are recorded in the GitHub release and test report.

## 5. Verified install behavior

- Fresh install works in Russian and English.
- Installer language can be detected from Windows or selected manually.
- Installed application launches, restarts and passes `--selftest`.
- Settings, language, profiles and history survive upgrade and uninstall.
- Uninstall removes program files but leaves
  `%LOCALAPPDATA%\BlackjackAssistant` intact.
- Portable and one-folder builds run without Python installed.

## 6. Data and security

- Core features require no internet connection.
- All image processing is local (MSS, OpenCV, NumPy).
- SQLite and settings live under `%LOCALAPPDATA%\BlackjackAssistant`.
- No game memory reads, code injection, input automation or network upload.
- No databases, credentials or personal data are committed to the repository.
- Installer and uninstaller never delete the user data directory.

## 7. Known limitations

1. **Live RADMIR RP compatibility is unverified.** The game was unavailable.
   Synthetic cards, bundled assets, scaled/overlapping layouts and the offline
   screenshot tester were used instead.
2. Recognition depends on card artwork, scale, contrast and overlap. Fine
   precision is not guaranteed; low-confidence results require confirmation.
3. Suit recognition is best-effort. Rank remains the primary recognition
   signal, and every result can be corrected manually.
4. The table models a single player hand. Split EV is computed exactly, but
   interactive multi-hand play and Monte Carlo re-splitting are not modelled.
5. RADMIR's server-side rules and random generator cannot be verified from a
   desktop app. "Independent generation" refers to the application's own model.
6. The executables are unsigned; Windows SmartScreen may warn.

## 8. Release history

| Version | State |
| --- | --- |
| v0.1.0 | Preserved |
| v0.2.0 | Preserved |
| v1.0.0 | Current stable release |

Repository: <https://github.com/Flu337/blackJack>
Release: <https://github.com/Flu337/blackJack/releases/tag/v1.0.0>
