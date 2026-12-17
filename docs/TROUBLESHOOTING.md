# Troubleshooting — Blackjack Assistant RADMIR RP 1.0.1

## Installation and launch

### Windows SmartScreen blocks the EXE

The release executables are not code-signed, so SmartScreen may show
"Windows protected your PC".

- Confirm the file was downloaded from
  <https://github.com/Flu337/blackJack/releases>.
- Choose **More info → Run anyway** only for a verified download.
- Do not disable SmartScreen globally.

### "This app can't run on your PC" or the EXE does not start

- Use Windows 10 or 11, 64-bit.
- Re-download the asset; a partial download cannot run.
- For the one-folder build, extract the whole ZIP and keep
  `BlackjackAssistant.exe` beside its `_internal` folder.
- Check antivirus quarantine. PyInstaller executables are sometimes flagged
  heuristically; restore only a verified file.

### The installer cannot write to Program Files

The installer requests administrator rights. Approve the elevation prompt, or
install for the current user by choosing a writable folder.

### The application starts but the window is off-screen

Use the tray icon's **Show table** action. If the window is still inaccessible,
delete only `settings.json` after backing it up; the application recreates it
with defaults.

### Python is missing

The released EXEs and installer bundle Python. Python is required only when
running from source.

## Recognition

### No cards are found

1. Open **Test Recognition**, load the bundled example and confirm it detects
   four cards. This checks the recognition stack independently of the game.
2. In live recognition, reselect the player and dealer regions after moving or
   resizing the game window, changing resolution or changing UI scale.
3. Make sure the card faces are visible, not covered by animations, tooltips or
   the mouse cursor.
4. Keep the capture rectangle around the cards but include a small margin.
5. Lower the confidence threshold slightly (for example from 55% to 45%).
6. Avoid capturing at the same moment as a deal/flip animation.

### Confidence is low or a card is marked "Needs confirmation"

The recognizer did not find a reliable rank/suit match. This is expected for
unusual card skins or heavy overlap. Correct the rank/suit manually and confirm
the card. Never accept a low-confidence card without checking it.

### A card was recognized twice

Use **Reset recognition tracking** or start a new round. The session tracks
slots and generation; repeated captures normally update the same slot. If the
layout changed enough that slots no longer align, clear the tracking and
capture again.

### A correct card was replaced by a wrong one

The correction controls are authoritative. Set the correct rank/suit and apply
again. If the issue repeats, use manual input; recognition never needs to be the
only input method.

### Suit is missing

Suit recognition is best-effort, especially for small cards or unusual pip
layouts. Rank remains usable for core strategy. Select the suit manually if
you need it for composition tracking.

### Recognition is slow

- Capture smaller player/dealer regions.
- Increase the auto-scan interval.
- Disable auto-scan when not needed.
- Close other screen-capture or overlay applications.

All processing is local; no network latency is involved.

### The screen is black or contains the assistant window

Some games or capture-protected windows return black frames. The assistant does
not bypass capture protection. Use manual entry or the offline tester with a
screenshot you are permitted to use.

## Mathematics and recommendations

### Recommendation uses the dealer's hidden card

It should not. Only the first dealer card (upcard) is used for the decision.
Additional dealer cards are final/hole cards used for settlement and history.
If you see otherwise, verify the version is 1.0.1 and report the exact cards and
rules.

### Changing the dealer's second card changes the recommendation

That is a bug. The recommendation must not change. Record the cards, rules and
version, then report it. The automated test
`test_game_state_ignores_hole_card_in_recommendation` covers this behavior.

### Probabilities do not sum exactly to 100%

Win, loss and push are rounded for display and include blackjack/surrender
outcomes according to the engine. Small rounding differences (typically under
0.1 percentage points) are expected. Large discrepancies should be reported.

### EV looks negative

EV is expected net result per unit bet. Standing on a weak hand can have a
negative EV even when it is the best available action. Compare the per-action
EV values.

### The profile numbers do not match observed cards

The profile is a model, not a live deck. The default is uniform/infinite-deck.
Custom profiles change both the recommendation and the simulation. Observed
frequency is historical data, not a prediction.

### Split or double behavior seems incomplete

SPLIT creates independent interactive hands and DOUBLE locks a hand after
exactly one card. Monte Carlo is unavailable during tracked split/double play
and does not model re-splitting. The aggregate SPLIT probability summary uses a
two-hand, no-re-split approximation; it is marked with `≈` and an explicit note
in the table, compact overlay and offline Test Recognition summary. See the
[User Guide](USER_GUIDE.md#split-and-double-play) for the expected workflow.

## Sessions, history and data

### Reset Rounds deleted my history

It should not. Reset Rounds only clears the current hand and session counter.
Clear History is a separate confirmed action on the History page. If saved
records disappeared after Reset, stop using the build and report the version and
steps.

### Clear History removed analytics

Clear History deletes saved round records, so win rate, net, ROI and card
frequency recalculate from the remaining records. This is expected. It does not
delete settings or profiles.

### History is missing after an upgrade

Check `%LOCALAPPDATA%\BlackjackAssistant\blackjack.db`. The installer and
uninstaller preserve this folder. If the file exists but the table is empty,
ensure you are using the same Windows user account.

### "Database is locked"

Close all assistant instances (including one in the tray) and retry. Do not run
the portable and installed versions simultaneously. If the problem persists,
back up `blackjack.db` and restart Windows.

### CSV export fails

Choose a writable folder such as Documents. Do not export into
`C:\Program Files` without elevation. Check free disk space.

### Settings or language do not persist

- Ensure `%LOCALAPPDATA%\BlackjackAssistant` is writable.
- Close the application normally so settings are flushed.
- Check antivirus/controlled-folder-access rules.
- If `settings.json` is corrupt, back it up, delete it and restart; the app
  recreates defaults.

## Language and display

### Some characters show as boxes

The UI uses Segoe UI and bundled Cyrillic-capable fallbacks. On stripped-down
Windows installations, install the standard Windows fonts. The shipped
application does not require custom fonts.

### Language does not change

Use **Settings → Language**. Switching is immediate. If only some labels change,
the build is inconsistent; reinstall 1.0.1. If the selection reverts after
restart, the settings file is not writable.

### Text is clipped at 125–150% display scaling

Resize the window or maximize it; pages scroll vertically. If controls remain
unreachable, report the resolution and scaling percentage. The layout is
designed for 1360×900 and larger, with scrolling on smaller displays.

## Compact mode

### Compact window is not on top

Click the pin button or enable **Always on top** in Settings. Some full-screen
games override always-on-top; use windowed/borderless mode.

### Compact window disappeared

Use the tray icon → **Compact mode**, or press `Ctrl+M` in the main window. If
the tray icon is hidden, check the Windows notification area overflow.

### Opacity makes the window hard to read

Adjust the opacity slider or disable transparency by setting it to 100%.

## Build and source

### `build.bat` fails

- Use Python 3.12 x64.
- Activate the project virtual environment or let the script create `.venv`.
- Install dependencies with `python -m pip install -r requirements.txt`.
- Run tests first: `python -m pytest -q`.

### Inno Setup is not found

Install Inno Setup 6:

```bat
winget install --id JRSoftware.InnoSetup --exact
```

The build script checks the standard Program Files and LocalAppData locations.

### PyInstaller build starts but exits immediately

Run the console build to see errors:

```bat
.venv\Scripts\python -m PyInstaller --noconfirm --clean --onefile --console --name BlackjackAssistantDebug main.py
```

Then run `dist\BlackjackAssistantDebug.exe --selftest`.

## Reporting a problem

Include:

- application version (1.0.1);
- Windows version and display scaling;
- whether you used manual input, live recognition or Test Recognition;
- exact cards, dealer upcard and configured rules;
- the expected and actual recommendation;
- a screenshot of the Test Recognition result when relevant;
- relevant lines from `%LOCALAPPDATA%\BlackjackAssistant\logs` if present.

Do not include personal or sensitive information. Live RADMIR RP compatibility
is currently unverified, so reports should state whether the issue reproduces
with the bundled example or an imported screenshot.
