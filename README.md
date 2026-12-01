# Civ Auto-Player

**Project Charter (November 30):** See [CHARTER.md](CHARTER.md) for the locked-in architecture and direction: a **pure vision-only** gameplay agent targeting **Science / Spaceship victory** on **Chieftain → Warlord** first (with read-only RAM restricted strictly to the external evaluation harness, ML/LLM on hold, and historical reports archived under `docs/archive/`).

- **Core test suite (100% green):** `python -m unittest discover -s .`
- **Local HTTP server/telemetry tests:** `python -m unittest discover -s tests/server`

Reliability engineering review (November 30): see [ENGINEERING_REVIEW.md](ENGINEERING_REVIEW.md) for five architectural bottlenecks, action-verification gaps, fixed-save 100-turn benchmark, metrics, and the prioritized plan.

Quiz evidence checks (November 26): the handler now cross-checks its leading
picture match against the printed manual-page range and offered prerequisites.
A clearly leading picture (similarity at least 0.50, lead at least 0.10) can be
accepted when its manual page and exactly one answer agree. Without a readable
page range the 0.60 minimum remains; readable contradictions always stop input.
These are similarity heuristics, not confidence probabilities. The failed Steam
Engine screen (0.596 similarity, page 115 within 111-120) now selects Physics and
Invention in captured-screen interaction tests. `quiz_assessment` events record
the scores, page evidence, answer matches and acceptance/rejection reason.
`quiz_pages.py` contains the manual's 67 page references. Fresh live acceptance
of this combined policy remains to be checked.

Quiz picture fix (November 25): the stored Electricity and Superconductor
illustrations were reversed. Both files now match the manual's labeled plates.
The captured `quiz_answer_unverified` screen from run `20261125T210932_12258a7a`
now selects Electricity -> Metallurgy and Magnetism. All 67 reference labels were
visually compared with the manual; regression tests preserve the corrected pair
and exercise the exact failed screen through simulated keyboard delivery.
This is offline captured-screen validation, not a new live-game acceptance.
The desktop tester copies the corrected assets and records their SHA256 hashes.

Production verification (November 25): `production_codes.py` decodes the shipped
DOS game's 45 non-unit projects, including buildings, spaceship parts and wonders.
Known codes produce a verified match or mismatch; unsupported codes remain
unverified. Building menu recovery requires memory and highlight agreement.
All six formerly unverified choices from run `20261125T180513_ef35b0be` pass
recorded-data regression checks. Historical logs are unchanged; live confirmation
is pending. Run `python -m unittest test_production_codes -v` for focused checks.

Desktop testing without Codex: double-click **Test Latest Civ Bot** on the
Desktop for one fresh Standard / Prince / Greek game from current Python source.
No AI service or Codex tokens are required. It stops on game end, an error,
1,000 native turns, or eight hours. Use **Stop Civ Test** for a graceful stop;
keep the launcher window open until it finishes. **Civ Test Reports** opens the
permanent report history. The final `REPORT.txt` opens automatically with the
stop reason, last observed performance, error excerpts and productivity findings.
Full logs, screenshots and source hashes remain in the linked game folder.
`test-reports/LATEST.txt` points to the most recently generated report.

City productivity diagnostics (`city_productivity.py`, November 25): the source
bot records `city_productivity` events and includes the report in matched-city
production traces. Three consecutive comparable native-turn intervals can flag
falling/stalled food reserves or stalled/slow shield accumulation. Disorder is
reported immediately. Each finding recommends an inspection; this first version
does not automatically change builds or worker assignments. Stockpile changes
are not gross yields, and supported-unit counts are not measured upkeep costs.
Population, build, building, roster, government and identity changes, turn gaps,
and shield resets restart the observation window. Live-game validation is pending.
Run `python -m unittest test_city_productivity -v` for focused checks.

## Current direction: one bot (November 21, 2026)

Expansion preference (November 22): ordinary usable land is sufficient; use a
minimum of four tiles between city centers, including diagonal and wrapped
distances. Prefer sites four to five tiles from the nearest owned city. Existing
home-defense and affordability checks still govern Settler production. Site
availability is reassessed every five turns and now records `expansion_site_audit`
events with rejection reasons and eligible coordinates. Eligibility is not proof
that founding has happened. The historical Athens run lacks a saved terrain map,
so its spacing audit establishes additional geometric candidates only.

Standard is the single active development baseline, with aggressive military hut
exploration in the normal launcher. It is the existing default, not a proven
tournament winner. Personality tournaments are retired; old policies, results,
and frozen packages remain available as historical evidence.

Run `./Start Autoplay.ps1` for one fresh Greek game using a snapshot of current
Python source, bounded to 60 turns and 30 minutes with one worker. Optional
parameters: `-Civilization Egyptians`, `-Turns 100`, `-HutScreenAudit`.
The runner requires the existing worker package for game assets and 2 GiB of
available commit memory. Check the printed supervisor logs for launch failures;
`build/baseline-session.json` records the game and output folder after preparation.
Use `./Stop Autoplay.ps1` to request a stop. Results stay local.

Priorities are reliable screen handling, verified action outcomes, trustworthy
unit accounting, and then economic and military decisions. Current quiz and
unit-accounting fixes have offline regression evidence; the combined Standard
configuration still needs live validation. Actual unit-support economics remain
unfinished. See [the testing standard](TESTING_STANDARD.md) for evidence gates.

Quiz audit: all 54 two-prerequisite answers match the manual's
[Copy Protection Answers](https://civfanatics.com/content/civ1/manual/civ1_man.htm)
section; the other 13 technology entries are outside that quiz section.
The Physics failure was a cancelled input at a native-turn boundary followed by
incorrectly excluding the correct answer. The current handler reads all answer
rows, observes highlight movement before Enter, retries the same answer after
undelivered input, and stops after three attempts. Captured-screen interaction
tests cover this sequence, dropped keys, and explicit success/failure messages.
A recorded screen exit is not itself proof of a correct answer; only the game's
verdict produces a verified result event. Live quiz acceptance still needs validation.

The desktop executable and older release instructions below describe packaged
builds; they do not automatically include current source fixes.

Local model experiments now record structured episodes and verified production
actions. See [LEARNING.md](LEARNING.md) for baseline commands, evaluation reports,
and training-data export. This foundation collects data; it does not yet train
model weights automatically.

For gameplay changes, follow [the testing standard](TESTING_STANDARD.md):
matched pre-founding starts, a short pilot, and targeted saved-position checks.
See [PROJECT_STATUS_20261115.md](PROJECT_STATUS_20261115.md) and
[CAPITAL_GROWTH_VALIDATION_20261115.md](CAPITAL_GROWTH_VALIDATION_20261115.md)
for the latest validated release (`20261115T170211Z`) and November 2026
controller reliability fixes.

BERZERKER is retired from active source profiles and future tournaments. Its launcher
is disabled; historical evidence is preserved in [BERZERKER.md](BERZERKER.md).

A bot that plays Sid Meier's Civilization (DOS) inside DOSBox by looking at
the screen and pressing keys / clicking, like a person would.

## Setup (one time)

- Python 3 with `pillow` and `numpy` (`pip install pillow numpy`).
- DOSBox config (`%LOCALAPPDATA%\DOSBox\dosbox-0.74-3.conf`) needs
  `output=openglnb` (crisp pixels for screen reading) and `autolock=false`
  (so the bot's mouse clicks land where it aims). Both are already set.

## Desktop app

Double-click **Civ Auto Player.exe** on the Desktop. It starts DOSBox if it
isn't running, waits while you get through Civ's startup menus to the map,
then takes over. Learned letters and stuck-screen screenshots are kept in
`%LOCALAPPDATA%\CivAutoPlayer`.

Rebuild after changing the code:

```
py -3.13 -m PyInstaller --noconfirm --distpath dist --workpath build "build/Civ Auto Player.spec"
```

## Playing from Python

1. Start DOSBox. At Civ's startup prompts choose **VGA**, any sound, and
   **1. Mouse and Keyboard** (the bot needs the mouse to set city production).
2. Start a new game or load a save, and get to the map.
3. Run:

```
python civbot.py              # play until stopped
python civbot.py --turns 50   # stop after 50 turns
python civbot.py -v           # log every decision
```

- **Pause:** click any other window. **Resume:** click back on DOSBox.
- **Stop:** press **F12** (or Ctrl+C in the console).

## Hardest levels

`--new-game emperor` sets up a fresh Emperor game by itself. The strategy
(fast expansion, a scout for huts, Temples + luxury tax against riots,
Monarchy, peaceful diplomacy, research order, wonders) lives in
`strategy.py` and `production.py`, and is explained in plain English in
"Civ Auto Player - Strategy Guide.txt" on the Desktop.

## What it does

| Situation | Action |
|---|---|
| Settlers | Found a city once they're 3+ squares from the nearest one on Grassland/Plains/Hills/River; improve land only once there are 10+ cities. |
| Militia, Phalanx, Musketeers, Riflemen, Mech. Inf. | Fortify as the city's garrison (1 per city early, 2 later); extras become scouts. |
| Legion, Chariot, Cavalry, Knights, etc. | Explore toward unexplored map (popping huts), keeping a heading and avoiding their own cities. |
| Ships, Diplomats, Caravans, aircraft | Sentry. |
| A city finishes something / "What shall we build?" | Defender, Settlers x3, Temple, then a rotation of Settlers, buildings and a second defender; the capital also builds key wonders. Never switches mid-build. |
| Science advisor | Picks the next advance from the research order in `strategy.py`. |
| "Civil Disorder" | Raises the luxury rate 10% (max 40%); lowers it again after a quiet spell. |
| Monarchy discovered | GAME menu -> REVOLUTION!, then picks Monarchy. |
| Rival leaders | Takes the peaceful answer (trade tech, accept peace, pay tribute); refuses to join their wars. |
| Quit / Retire / Save / Load prompts | Always cancelled. |
| Other popups and full-screen pictures | Default choice / dismissed. |

## Files

- `civbot.py` - main loop, screen reading, unit decisions
- `production.py` - reads the production menu and chooses what to build
- `strategy.py` - research order, government, wonders, luxury settings
- `menus.py` - finds rows in the game's menus (science, luxuries, GAME menu)
- `ocr.py`, `glyphs.json` - reads the game's text (letters learned from the screen)
- `winio.py` - finds the DOSBox window, captures it, sends keys/clicks
- `shot.py` - debugging: send keys then save a screenshot
- `logs/` - screenshots saved when the bot gets stuck

## Limitations

It's a rule-based player, not a strong one: no caravan wonder-rushing, no
tile micromanagement, no naval play, no deliberate wars. Letters the OCR hasn't seen yet
show as `?` (unit names still match by similarity); new ones are recorded in
`unknown_glyphs.json`.

## Recent movement and defense fixes

Settlers, workers, and reinforcements now use shortest land routes on the
wrapping world map, avoiding foreign cities, foreign units, and treaty
obstacles remembered for 20 turns. Site and worker-job selection excludes
unreachable targets. A treaty obstacle no longer permanently blacklists a
city site or automatically converts a settler into a worker.

Small capitals now request two defenders. Production avoids additional
units when a defended city reaches its estimated support limit and a
building is available, and avoids Settlers in size-one cities when another
choice is available. Support limits remain estimates learned from play.

Run the focused regression checks with `python -m unittest test_navigation -v`.
These changes are in the Python source; rebuild the desktop executable to
include them.

## Menu reliability fixes

The narrow government-selection dialog is recognised separately from the
generic popup-width detector. Its highlight is checked before confirming
Monarchy. Idle detection ignores map animation, resets on actual turn
progress, and reports an unknown stalled screen instead of waiting forever
or blindly pressing Enter.

Production parsing accepts both `1 turn` and `2 turns`, including the small
capital-letter font. Keyboard movement uses physical row spacing even if OCR
misses an intermediate row. Forced defender/Temple choices remain pending
until the menu accepts the selection, so a retry cannot silently replace a
defensive order with a new model choice.

Diplomacy recognises the three-option conversation menu separately from
tribute/trade offers, and chooses Welcome peace instead of a military
proposal. The bot checks the visible highlight before confirming either a
diplomacy answer or a production choice. Repeated unchanged menus stop the
bot after two attempts and save a screenshot for review; portrait animation
does not reset the retry count. Production choices in later turns no longer
trigger the old accept-whatever-is-highlighted fallback.

Run screenshot-based menu checks and movement checks with:
`python -m unittest test_navigation test_menus -v`.

## Scout and expansion coordination

Production and unit assignment share a target of two explorers from the early
game. Surplus Militia take exploration assignments before routine reinforcement
jobs. A peaceful city keeps at least one defender; threatened cities retain
their full required garrison. Explorer assignments stay active after blocked
moves: they skip the turn instead of fortifying permanently. Nearby unescorted
barbarian diplomats remain bounty targets. Early expansion still takes priority
over optional scout production.

Invested non-unit builds (including wonders such as Hanging Gardens) survive
routine garrison checks and initial city reviews when no hostile attackers are
detected within three squares. Real nearby threats or disorder can still force
a change. Completed buildings are eligible for a new order. This protects
construction continuity but depends on the current enemy-detection data.

Run all regression checks with:
`python -m unittest test_navigation test_menus test_scouts -v`.

## Batch trials

See [BATCH.md](BATCH.md) for bounded multi-game trials, automatic fresh-game
restarts, watchdog recovery, resume, and stopping. Short pilots validate resets;
turn-limited trials are recorded as truncations, not complete games or wins.
Batch recordings can be reported with `python evaluate.py --runs-dir batches`.

## Optional production memory

See [PRODUCTION_MEMORY.md](PRODUCTION_MEMORY.md) for conservative outcome labels,
human-confirmed annotations, verified dataset construction and opt-in local-model
experience retrieval. Memory is disabled by default; it does not train model
weights. Reports separate policies by the frozen memory artifact fingerprint.

See [QWEN_BENCHMARK.md](QWEN_BENCHMARK.md) for the smaller-model candidate.
Qwen3 4B Instruct passed saved-prompt latency/validity tests on CPU and GPU;
strategic quality is unproven. Its separate `dist-qwen` build preserves the
active rules-only autoplay executable.

## City-danger machine learning prototype

[CITY_DANGER.md](CITY_DANGER.md) describes our logistic-regression predictor,
trained from scratch on recorded city-turn data. It remains offline: its first
held-out capture test failed. A separate `dist-danger` build records richer
enemy/ownership telemetry for future training without changing game decisions.
