# Release Notes — v1.0.0

Blackjack Assistant RADMIR RP reaches its first stable production release.
This release preserves Stage 1/2 functionality and focuses on correctness,
offline verification, usability and Windows packaging.

## Highlights

- **Dealer hidden-card isolation:** recommendations and Monte Carlo use only the
  dealer upcard. Hole/final cards are used solely for settlement and history.
- **Offline Test Recognition:** import PNG/JPG/JPEG screenshots, draw player and
  dealer regions, inspect highlighted cards with confidence, correct ranks and
  suits, review the engine result and explicitly transfer cards to the table.
- **Suit recognition:** best-effort suit detection from the local card artwork,
  alongside the existing rank recognition and manual correction.
- **Reliability fixes:** duplicate-safe repeated captures, low-confidence
  confirmation, no silent replacement of correctly entered cards, and a clear
  TEST MODE versus LIVE SCREEN CAPTURE distinction.
- **Reset Rounds:** resets the current hand and session counter without deleting
  saved history. Clear History remains separate and confirmed.
- **UI polish:** responsive table, history and six-page navigation, clearer
  dealer state, complete card artwork and refreshed screenshots.
- **Full Russian/English localization:** 480 keys in each language, Russian by
  default, live switching, persistence and bilingual installer/uninstaller.
- **Production builds:** portable one-file EXE, one-folder ZIP, bilingual
  installer and complete source archive.

## Validation

- 233 automated tests passed locally.
- Software rendering, database, session and installer checks completed.
- Fresh Russian and English installs, upgrade from v0.2.0, uninstall and user-data
  preservation were exercised locally.
- All packaged executables passed `--selftest`.

**Live RADMIR RP compatibility is UNVERIFIED.** The game was unavailable during
development. Recognition was tested with bundled card assets, synthetic layouts,
scaled/overlapping cards and imported screenshots only. Server-side rules and the
game's random generator were not inspected.

## Known limitations

- Recognition is heuristic and sensitive to card skin, scale, contrast and
  overlap; low-confidence results require confirmation.
- Suit detection is best-effort; rank is the primary signal.
- One player hand is modelled. SPLIT EV is calculated, but interactive
  multi-hand play and Monte Carlo re-splitting are not simulated.
- Probability profiles describe the application's independent model, not the
  game's server-side generator.
- Executables are unsigned; Windows SmartScreen may warn.

See [TEST_REPORT.md](TEST_REPORT.md), [USER_GUIDE.md](USER_GUIDE.md) and
[TROUBLESHOOTING.md](TROUBLESHOOTING.md) for details.
