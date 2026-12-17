# Blackjack Assistant RADMIR RP — User Guide

Version 1.0.1 · Windows 10/11 x64

## Contents

1. [Installation](#1-installation)
2. [First launch](#2-first-launch)
3. [Manual card input](#3-manual-card-input)
4. [Recommendations and probabilities](#4-recommendations-and-probabilities)
5. [Monte Carlo simulation](#5-monte-carlo-simulation)
6. [Probability profiles](#6-probability-profiles)
7. [Live screen recognition](#7-live-screen-recognition)
8. [Offline Test Recognition](#8-offline-test-recognition)
9. [Language switching](#9-language-switching)
10. [Analytics](#10-analytics)
11. [History, Reset Rounds and Clear History](#11-history-reset-rounds-and-clear-history)
12. [Compact mode](#12-compact-mode)
13. [Data, backup and privacy](#13-data-backup-and-privacy)
14. [Troubleshooting](#14-troubleshooting)
15. [Important limitations](#15-important-limitations)

---

## 1. Installation

### Installer

1. Download `BlackjackAssistant-Setup.exe` from the
   [v1.0.1 release](https://github.com/Flu337/blackJack/releases/tag/v1.0.1).
2. Run the installer. Windows may show a SmartScreen warning because the build
   is not code-signed; choose **More info → Run anyway** only if the file came
   from this repository.
3. Choose Russian or English. The installer also attempts to detect the Windows
   UI language.
4. Select the installation folder and finish. A desktop shortcut is optional.
5. Launch **Blackjack Assistant** from the Start menu or desktop.

The installer requires Windows 10/11 x64. Python and development tools are not
required on the target computer.

### Portable versions

- `BlackjackAssistant.exe` is a single-file portable build. Run it from any
  writable folder.
- `BlackjackAssistant-Windows-x64.zip` contains the one-folder build. Extract
  the entire archive first and run `BlackjackAssistant.exe` inside it. Do not
  move the EXE out of its folder.

Portable and installed versions share the same user-data folder. Running both
at the same time is not recommended.

## 2. First launch

The interface opens in Russian for a new installation. Use the language
selector in **Settings** to change it at any time.

The navigation panel contains six sections:

| Section | Purpose |
| --- | --- |
| **Table** | Enter cards, see the recommendation and record rounds |
| **Recognition** | Capture live screen regions and review detected cards |
| **Test Recognition** | Import a screenshot and test recognition offline |
| **Analytics** | Win rate, net units, ROI, card frequencies and trends |
| **History** | Browse, export and delete saved rounds |
| **Settings** | Rules, profiles, simulation, recognition, language and UI |

Keyboard shortcuts: `Ctrl+1`…`Ctrl+6` switch sections, `Ctrl+M` opens compact
mode, `Ctrl+Z` undoes the last card entry.

## 3. Manual card input

Manual input is always available and never depends on recognition.

![Blackjack table](screenshots/table.png)

1. On the **Table** page choose **Player** or **Dealer** under **Deal to**.
2. Press a rank button: `2`–`10`, `J`, `Q`, `K`, `A`.
3. Repeat for every visible card. The dealer's first card is the upcard; add
   further dealer cards only when they become visible.
4. The player total, dealer total, recommendation and probabilities update
   automatically.

### Suit selection

Suits are cosmetic for the core recommendation when the configured profile is
uniform, but they matter for card-composition tracking and non-uniform custom
profiles.

- **Auto suit** assigns a random suit. This is the default and is appropriate
  for basic strategy practice.
- Turn **Auto suit** off and click a suit button (spades, hearts, diamonds,
  clubs) before adding a card to choose it explicitly.

### Correcting entries

- **Undo** removes the most recently added card.
- **Clear** empties both hands without recording anything.
- To correct an existing card, use recognition review or clear and re-enter the
  hand. Manual entry is intentionally simple; recognition rows offer direct
  rank/suit correction.

### Natural blackjack

A two-card 21 (`A` + ten-value card) is treated as a natural blackjack and pays
the configured ratio. A 21 made with more than two cards is an ordinary 21.
The dealer's natural is handled by the peek rule when enabled.

## 4. Recommendations and probabilities

The side panel shows:

- **Recommended action** — `HIT`, `STAND`, `DOUBLE`, `SPLIT` or `SURRENDER`.
- **Expected value (EV)** — expected net result per unit bet for the best legal
  action. Higher is better; negative values are possible.
- **Win / Loss / Push** — probability of each settled outcome under the current
  rules and card profile.
- **Bust** — probability that the player's hand busts from this position.
- **Dealer final** — modelled final-total distribution from the visible upcard.
- Per-action EV buttons — compare the available actions.

### Dealer upcard versus final hand

While the player is deciding, the assistant uses **only the dealer's first
card** (the upcard). Any additional dealer cards are the hole/final cards and
are used only for settlement and history.

This is deliberate: entering the dealer's hidden card must not change the
recommendation. The table hides the second dealer card behind a card back until
it is entered as a final card. The recommendation panel will still use only the
upcard, and the dealer hint says so explicitly.

### Rules that affect the result

Configure rules under **Settings → Rules**:

- dealer hits or stands on soft 17;
- blackjack payout (for example 3:2 or 6:5);
- double availability and double after split;
- split availability, maximum splits, hit split aces, re-split aces;
- surrender availability and fraction;
- dealer peek for blackjack.

Changing a rule invalidates the cached analysis and recalculates immediately.

### SPLIT and DOUBLE play

When **SPLIT** is confirmed, the original pair becomes two independent hands.
Each hand has its own cards, total, stake and recommendation. Select a hand
panel to make it active, enter the second card for each new hand, and complete
hands with the normal HIT/STAND/DOUBLE actions. Re-splitting follows the
configured split limit and ace rules.

When **DOUBLE** is selected, the card must be confirmed again. The DOUBLE
opportunity panel shows whether DOUBLE is recommended, its exact EV and
win/loss/push/bust probabilities, the doubled stake and the expected net result
for the current base bet. Press **CONFIRM DOUBLE** to apply it. Exactly one
additional card is accepted; the hand then becomes `DOUBLE_COMPLETE`, receives
no further player actions and is settled with the doubled stake. DOUBLE after
split is offered only when double-after-split (DAS) is enabled.

During a tracked split/double round the base-bet field is locked. Monte Carlo
and player-side recognition application are unavailable until the tracked round
is finished; manual card entry remains available.

**SPLIT EV model and limits.** SPLIT EV treats `max_splits` as the total number
of split operations in the round. Re-splitting is chosen only when it is better
than continuing. A post-split re-split decision uses the remaining round-wide
budget but does not jointly model future split-budget contention with all other
unfinished hands. Interactive play still enforces the configured total limit.

The probability summary shown for a recommended **SPLIT** action is
approximate: it models two independent hands and no later re-split. The table,
compact overlay and offline Test Recognition summary mark the affected values
with `≈` and show an explicit note. The SPLIT EV itself uses the configured
split and re-split rules. Monte Carlo is disabled while a split/double round is
tracked and its SPLIT simulation does not re-split.

## 5. Monte Carlo simulation

Press **Monte Carlo** on the Table page.

- Choose a sample count (the default list comes from the application).
- The simulation samples independent card draws according to the active
  probability profile.
- Results are shown as win/loss/push/bust estimates with a comparison to the
  exact calculation.
- The simulation runs in a background worker, so the interface stays
  responsive. **Cancel** stops a long run.

Monte Carlo is an estimate. The primary HIT/STAND/DOUBLE/SPLIT recommendation
and expected value come from the model-exact engine. HIT/STAND/DOUBLE/SURRENDER
probability summaries are exact within the configured independent-draw model; a
recommended SPLIT probability summary is approximate (two hands, no re-split)
and is marked accordingly. Monte Carlo is disabled while a split/double round is
tracked, and its SPLIT simulation still does not model re-splitting.

**Hidden-card rule:** the simulator receives only the dealer upcard, never the
hole card.

## 6. Probability profiles

A probability profile defines the relative frequency of each rank in the
independent-generation model. The default **Uniform** profile gives each rank
an equal chance, matching an infinite fresh deck for strategy practice.

Under **Settings → Probability Profiles**:

- select an existing profile;
- edit each rank weight from `0` to `1000`;
- **Update profile** saves changes under the current name;
- **Save as new** creates a named profile;
- **Delete** removes a non-default profile;
- **Reset uniform** restores equal weights.

Weights are normalized internally; they do not have to sum to 100. A zero
weight removes that rank from the model. The active profile is shown in the
status bar and used by the exact recommendation and Monte Carlo.

These profiles model the application's own independent generation. They do not
claim to reproduce or verify RADMIR's server-side random generator.

## 7. Live screen recognition

![Recognition page](screenshots/recognition.png)

Recognition reads screen pixels locally with MSS, OpenCV and NumPy. It does not
read game memory, inject code, move the mouse or automate play.

### Select the capture regions

1. Open the game and arrange the table so the player and dealer cards are both
   visible.
2. In **Recognition**, click **Select area** for the player and drag a rectangle
   around the player's card row.
3. Repeat for the dealer's card row.
4. The region is stored as desktop coordinates. If you move the game window,
   select the regions again.

Use **Capture player** / **Capture dealer** for a single region, or **Capture
game screen** to capture both. **Reset recognition tracking** clears the
slot-tracking state for the current round.

### Confidence and confirmation

Set the confidence threshold in **Settings → Recognition** or on the
Recognition page. A card below the threshold is marked **Needs confirmation**
and is not applied silently.

The review tables show:

- slot number;
- rank and suit;
- confidence percentage;
- status.

Correct a rank or suit using the dropdowns, then apply the confirmed cards.
Uncertain cards must be confirmed explicitly. Cards that vanish or move do not
silently replace cards that were entered correctly.

### Repeated captures and duplicates

The recognition session tracks card slots and the game-state generation.
Repeated captures update the same slot rather than appending duplicate cards.
Cards already present in the hand are not added twice. Starting a new round or
clearing the table begins a new generation and resets the tracking.

### Auto-scan

Enable **Auto-scan during game** and choose an interval to capture repeatedly.
Auto-scan is optional; manual capture and manual entry remain available.

### If recognition fails

Return to manual input at any time. Clear the recognized cards, enter the cards
manually and continue. Recognition is an assistant, not a requirement.

## 8. Offline Test Recognition

![Test Recognition page](screenshots/test-recognition.png)

**Test Recognition** is a separate test mode for checking the recognizer without
launching the game. It is clearly labelled **TEST MODE · OFFLINE IMAGE**.

1. Click **Load example** to use the bundled synthetic blackjack table, or
   **Import image** to open a PNG, JPG or JPEG screenshot.
2. If needed, click **Select player region** and **Select dealer region**, then
   drag each rectangle on the image.
3. Click **Detect cards**.
4. Review the highlighted card boxes and the rank/suit/confidence table.
5. Correct any rank or suit with the dropdowns; remove a false detection if
   necessary.
6. The **Result before transfer** panel shows the player total, dealer upcard,
   recommendation and probabilities calculated by the same exact engine.
7. Click **Review and use on table…** to confirm the transfer.

Cards are transferred to the Table page only after confirmation. If any card is
still uncertain, a second confirmation explains the risk. **No test card is
written to game history automatically.** A round is saved only if you later use
**End round** on the Table page.

Use **Save regions** to reuse the same relative player/dealer rectangles for
the next imported image. Regions are stored as fractions of image width and
height, so they still work when the screenshot resolution changes.

The example image contains A♠ + 9♥ for the player and 10♦ + 7♣ for the dealer.
Only the dealer upcard (10♦) is used for the recommendation.

## 9. Language switching

- Default language for new installations: **Russian**.
- Open **Settings → Language** and choose **Русский** or **English**.
- The entire interface changes immediately; no restart is required.
- The selection is saved to `settings.json` and restored on the next launch.
- Technical terms `HIT`, `STAND`, `DOUBLE`, `SPLIT` and `SURRENDER` remain
  recognizable in both languages, with Russian explanations in the interface.
- The installer and uninstaller have their own Russian/English UI.

If a language does not appear, restart the application once and check that the
data folder is writable.

## 10. Analytics

![Analytics page](screenshots/analytics.png)

Analytics summarises saved rounds only; test images and unrecorded hands do not
appear.

- **Rounds, wins, losses, pushes** — totals.
- **Win rate** — wins divided by settled rounds.
- **Net units** — sum of recorded net results.
- **ROI** — net relative to total bets.
- **Adherence** — how often the recorded action matched the recommendation.
- **Card frequency** — observed player/dealer rank counts versus the active
  profile's theoretical distribution.
- **30-day trend** — daily rounds, outcomes, win rate and net.

Press **Refresh** after external database changes. The data is local; nothing is
uploaded.

## 11. History, Reset Rounds and Clear History

![History page](screenshots/history.png)

### New round

**New round** clears the current hands and advances the session round counter.
It does not save a result and does not delete any history.

### End round

**End round** opens the result dialog, records the outcome, action, bet, EV and
probability snapshot, and writes the round to SQLite. This is the only normal
path that creates a history record.

### Undo

`Ctrl+Z` or **Undo** removes the most recently entered card. It does not change
saved history.

### Reset Rounds

**Reset rounds** on the Table page clears the current hand and resets the
session round counter to zero after confirmation.

It **never** deletes saved rounds, analytics, settings, probability profiles or
the database. A message confirms that history was not changed.

### Clear History

**Clear history** is on the History page, is separate from Reset Rounds, and
requires explicit confirmation. It deletes saved round records and therefore
changes analytics. It does not reset settings or profiles.

To delete one record, select its row and use **Delete selected**.

### Export and restart recovery

**Export CSV** writes the saved round history to a file you choose. History is
stored in SQLite and is available again after restarting the application or
Windows.

## 12. Compact mode

Press **Compact mode (Ctrl+M)** in the sidebar or use the tray menu.

![Compact mode](screenshots/compact.png)

The compact window is frameless, resizable and optionally always-on-top. It
shows the dealer/player cards, totals, recommendation, EV and a short
explanation.

- Drag the window by its background to move it.
- The pin button toggles always-on-top.
- The open button returns to the main window.
- The minimize button hides the compact overlay.
- The opacity slider adjusts transparency.
- The size grip resizes the window.

Compact mode uses the same shared state and upcard-only recommendation as the
Table page. It never reveals the dealer's hole card.

## 13. Data, backup and privacy

User data is stored in:

```text
%LOCALAPPDATA%\BlackjackAssistant\
  settings.json      settings, rules, profiles, language, regions
  blackjack.db       SQLite history
  logs\              optional logs
  exports\           CSV exports
```

- No internet connection is required for core features.
- Recognition and image processing are local.
- No game memory is read and no code is injected.
- Credentials, databases and personal exports are not part of the repository.
- The installer and uninstaller do not remove the data folder.

To back up, close the application and copy the entire
`%LOCALAPPDATA%\BlackjackAssistant` folder. To restore, close the application
and replace the folder contents.

## 14. Troubleshooting

See [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for detailed steps. Common checks:

- **SmartScreen warning:** the build is unsigned. Verify the download source.
- **No cards detected:** reselect both regions after moving/resizing the game;
  increase contrast; lower the confidence threshold slightly; use Test
  Recognition with a screenshot first.
- **Wrong rank or suit:** correct it in the review table, or use manual input.
- **Interface freezes during simulation:** cancel the simulation; use a smaller
  sample count.
- **Language did not persist:** check that `%LOCALAPPDATA%\BlackjackAssistant` is
  writable and that the application closed normally.
- **Reset did not remove history:** by design. Reset Rounds only resets the
  session counter; use Clear History to delete records.
- **Database locked:** close other instances of the application and retry.

## 15. Important limitations

- **Live RADMIR RP compatibility is UNVERIFIED.** The game was unavailable
  during testing. Validation used bundled assets, synthetic layouts and
  imported screenshots.
- Recognition is heuristic and sensitive to card skin, scale, overlap,
  animation and display scaling.
- Suit detection is best-effort; rank is the primary signal.
- Interactive SPLIT/DOUBLE play is implemented. Monte Carlo still does not
  model re-splitting and is disabled while a split/double round is tracked. The
  aggregate SPLIT probability summary uses a two-hand, no-re-split approximation
  and is visibly marked with `≈`; SPLIT EV follows the configured split rules.
- Probability profiles describe the application's independent model, not the
  game's server-side generator.
- Recommendations are mathematical estimates, not guarantees. Gambling carries
  financial risk.
