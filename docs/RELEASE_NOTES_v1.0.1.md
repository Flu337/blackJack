# Release Notes — v1.0.1

Blackjack Assistant RADMIR RP 1.0.1 is a feature and correctness update. It
preserves the existing engine, independent card-generation model, recognition,
history, analytics, bilingual interface, installer and v1.0.0 release assets.

## Highlights

- **Interactive SPLIT:** confirmed split hands become independent hands with
  separate cards, totals, stakes and recommendations. An active hand can be
  selected, played to completion and re-split within the configured rules.
- **Correct SPLIT mathematics:** the split evaluator now distinguishes
  continuing versus re-splitting and treats `max_splits` as a true round-wide
  split-operation limit. Split 21 is an ordinary 21, surrender is unavailable
  after a split, and DAS/split-ace rules are enforced.
- **Hustle Online DOUBLE play:** a confirmed DOUBLE locks the hand into
  `DOUBLE_PENDING_CARD`, accepts exactly one card and automatically changes it
  to `DOUBLE_COMPLETE`. The doubled stake is settled correctly, and each hand
  can be doubled at most once.
- **DOUBLE opportunity panel:** shows `DOUBLE RECOMMENDED`,
  `STRONG DOUBLE OPPORTUNITY`, `DOUBLE AVAILABLE BUT NOT OPTIMAL` or
  `DOUBLE NOT AVAILABLE`, with a short explanation, one-card win/loss/push/bust
  probabilities, doubled stake, expected net monetary result and a functional
  **CONFIRM DOUBLE** button.
- **Split/double history:** an additive SQLite schema v2 stores ordered
  per-hand snapshots for new rounds. Legacy rows and columns are preserved and
  a local backup is created before the first migration.
- **Unicode-safe recognition:** card assets are read through Python file I/O
  and decoded in memory, so recognition works from Cyrillic and other
  non-ASCII paths on Windows.
- **Versioning:** application, executable, installer, source archive and release
  metadata now report version 1.0.1.

## Important behavior

- DOUBLE is recommended only when its EV is the highest among available
  actions; the decision uses the player's two cards, the visible dealer upcard,
  the configured probability profile, payouts and rules.
- Only one additional card is simulated for DOUBLE, followed by automatic
  stand. Monte Carlo is unavailable while a split/double round is tracked and
  still does not re-split.
- A probability summary for a recommended SPLIT action is explicitly marked as
  approximate in the table, compact overlay and offline Test Recognition summary.
  It models two hands and no re-split; SPLIT EV applies the configured split and
  re-split rules.
- The table, history and compact overlay display separate split hands. User
  settings, probability profiles and historical records from v1.0.0 remain
  usable.

## Upgrade notes

- Existing settings and profiles are preserved.
- Existing history is preserved. The first v1.0.1 launch creates a
  `blackjack.db.pre-v2-*.bak` backup and adds the new hand snapshot column.
- The installer and uninstaller continue to leave
  `%LOCALAPPDATA%\BlackjackAssistant` untouched.
- The Windows CI workflow verifies an in-place upgrade from v1.0.0 using an
  isolated runner fixture, not a user's local database.

## Validation

- 286 automated tests pass.
- Windows CI verifies the test suite, self-test, one-file/one-folder packages,
  portable ZIP, installer compilation and checksums.
- The packaged and installed applications pass `--selftest`, including the
  SPLIT/DOUBLE checks.
- The Windows CI installer checks cover English and Russian `/LANG` selection,
  the registered installer language, localized Start-menu uninstall shortcuts
  and installed-application self-tests.
- The v1.0.0-to-v1.0.1 upgrade test confirms settings, profiles, history rows
  and the pre-migration backup.

**Live RADMIR RP compatibility remains UNVERIFIED.** The game was unavailable
during testing; recognition was validated with bundled cards, synthetic
layouts, a Cyrillic asset path and the offline screenshot tester.

## Known limitations

- Recognition is heuristic and best-effort, particularly for unusual card art
  and heavy overlap.
- Monte Carlo is disabled during tracked split/double play and does not model
  re-splitting.
- The aggregate initial SPLIT probability summary uses a two-hand, no-re-split
  approximation and is visibly marked with `≈` and an explicit note. SPLIT EV
  follows the configured split and re-split rules.
- Re-split EV does not jointly model budget contention with other unfinished
  hands; the interactive total limit is still enforced.
- Executables are unsigned, so Windows SmartScreen may warn.

See [TEST_REPORT.md](TEST_REPORT.md), [USER_GUIDE.md](USER_GUIDE.md) and
[TROUBLESHOOTING.md](TROUBLESHOOTING.md) for details.
