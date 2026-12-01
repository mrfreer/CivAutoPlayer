# Experimental parallel Civilization

Latest large batch: `batches/parallel-test-20261018-093636`, twelve workers on
the live-verified `dist-menu-focus` build for a fresh twelve hours, approximately
9:36–9:38 a.m. through 9:36–9:38 p.m. October 18. No turn cap; automatic
restarts; data recording and execution-scoped keep-awake enabled. See its
`RUN.md` for settings. The ML candidate remains offline.

Current default: `dist-menu-focus/Civ Auto Player.exe`. Fixes unhighlighted
government/science list focus, confines highlight reads to the dialog, and
verifies actual government before reporting success. All 210 tests pass;
both final live trials in `parallel-test-20261018-092909` verified Monarchy,
including an initially unhighlighted dialog. Both were stopped deliberately
after verification. No new large collection is running. See
`GOVERNMENT_FOCUS_REPAIR.md` for exact evidence and remaining limits.

Current experimental default: `dist-exploration-spread/Civ Auto Player.exe`.
Explorers prefer separate frontier assignments, prioritizing coverage over
grouping for combat strength. Assignments expire after three unrefreshed turns;
shared passages and sole-frontier routes remain allowed. 205 tests and 10/10
packaged screen checks pass; no live assignment trial has run yet.
See `EXPLORATION_POLICY.md`. No new game batch was started for this update.

Current experimental default: `dist-exploration/Civ Auto Player.exe`.
Frontier-first exploration remembers observed terrain across scrolling,
prioritizes unknown areas over huts, and avoids repeated no-gain viewpoints.
All previous project/counterattack safeguards are included. 202 tests and
10/10 packaged screen smoke checks pass. No new live collection was launched;
government-menu recognition still blocks scaling. See `EXPLORATION_POLICY.md`.

Current experimental default: `dist-project-safety/Civ Auto Player.exe`.
Invested-project protection, switch-aware completion tracking and redundant
unit-selection prevention pass 195 tests, including the exact Pyramids
incident. Live attempts: `parallel-test-20261018-083359` (startup city-view
recognition failure) and `parallel-test-20261018-083545` (105 completed turns, government
highlight failure). No full live acceptance pass or new twelve-worker batch.
See `PROJECT_SAFETY_REPAIR.md`; resolve menu recognition before scaling.

Current parallel-launch default: `dist-counterattack/Civ Auto Player.exe`.
Adds a limited defensive counterattack reserve and fixes movement unit-ID
lookup across civilizations. See `COUNTERATTACK_POLICY.md`. One live trial
completed 150 turns (`parallel-test-20261018-081812`); it did not exercise
actual counterattack combat. No new overnight collection is running.

City spacing update: `batches/parallel-test-20261017-225514`, twelve workers
on `dist-city-spacing/Civ Auto Player.exe`. Five-tile minimum center distance;
fresh founding checks remove missing-marker and screen-only bypasses.
Prior 22:10 batch stopped cleanly with data retained. Original deadline stays
October 18, 6:15:38 a.m. See `CITY_SPACING_REPAIR.md`.

Movement update: `batches/parallel-test-20261017-221057`, twelve replacement
workers using `dist-movement-guard/Civ Auto Player.exe`. Prior 21:58 batch
stopped cleanly; all data retained. Deadline remains October 18 at 6:15:38 a.m.
See `MOVEMENT_REPAIR.md` for per-unit rejected-move memory and validation.

Applied late-screen update: `batches/parallel-test-20261017-215845`, twelve
replacement workers using `dist-late-screens/Civ Auto Player.exe`. Original
deadline preserved: October 18 at 6:15:38 a.m. local. Prior 18:15 batch stopped
cleanly with all data retained. Validation: 174 tests and 322/322 packaged
recognition cases. See `LATEST_UNKNOWN_SCREEN_ANALYSIS.md` for scope and limits.

Latest run: `batches/parallel-test-20261017-181538`, launched October 17 around
6:15 p.m. on `dist-runtimechecked-v2/Civ Auto Player.exe`. The user requested
12 concurrent workers for a fresh 12 hours, ending approximately 6:15–6:18 a.m.
October 18. No turn cap; automatic restarts after endings or technical stops.
The noon batch below was stopped cleanly and its data retained. See
`RUNTIME_CONTROL_REPAIR.md` for the repaired build's validation.

## Earlier runs

Continuous twelve-hour run started October 17 around noon:
`batches/parallel-test-20261017-120016`. Command: `-Workers 12
-GamesPerWorker 1000 -Turns 0 -MaxSeconds 43200 -StallSeconds 600 -MaxHours 12`.
Twelve concurrent workers restart after game endings and technical stops;
they stop around midnight. See that run's `RUN.md` for settings and reporting.

The current candidate is `dist-generalized-final/Civ Auto Player.exe`.
See `GENERALIZED_RECOGNITION.md`: dialog layout and palette inference replace
leader-artwork special cases, selection is verified after rendering settles,
and red narration contributes to progress signatures. The archaeology scene
is a confirmed defeat, as verified by the user. Original recordings are kept;
the three such episodes in the twelve-game run now have outcome annotations.
Two final-build validation games completed 150 turns each without control or
state-decode errors: `batches/parallel-test-20261017-114806`.

Twelve long-game attempts were launched October 17 under
`batches/parallel-test-20261017-111352`: 12 concurrent workers, one attempt
each, no turn cap (`-Turns 0`), 12-hour game/batch limit, ten-minute stall
watchdog, seven-second launch stagger. Technical failures stop that worker;
they are not silently replaced or counted as full games. Victory detection
is still unavailable; unknown endings remain technical failures for review.
An earlier launch (`parallel-test-20261017-111210`) failed because the bot
rejects `--turns 0`. The runner now omits the bot's `--turns` option in this
mode; command-line and subprocess regression tests cover this behavior.

50-worker ramp request (October 17): launches stopped at eight when available
committed-memory headroom fell below the 3 GiB launch reserve. The next snapshot
showed 2.38 GiB free committed-memory allowance and 3.07 GiB free physical RAM.
All eight completed 20 turns (`turn_limit`, 98.14–147.19 seconds). Results:
`batches/parallel-test-20261017-110639`, including `launch.json` with requested
and actual worker counts. This is not a 50-instance validation. It also does
not invalidate the earlier 18-instance result: available allocation headroom
varies with other applications and startup demand.

The launcher accepts requests up to 50. Requests above 18 require readable
Windows memory telemetry and stop launching when free committed-memory
allowance is below 3 GiB or free physical RAM is below 1 GiB. Existing workers
finish their bounded trials. This launch guard does not monitor later memory
growth and is not an unattended capacity guarantee.

18-worker capacity check (October 17): all 18 completed 20 turns with
`turn_limit`, no supervisor errors, in 102.16–152.22 seconds (mean 121.35).
Results: `batches/parallel-test-20261017-110242`. Used
`-Workers 18 -LaunchDelaySeconds 1 -Turns 20 -StallSeconds 180` so starts
overlapped sufficiently to observe all 18 actively playing simultaneously.
At that snapshot CPU load was 29%, free physical memory about 1.87 GiB,
and free committed-memory allowance about 0.97 GiB. These are snapshots,
not peak measurements. This memory margin is tight for unattended use;
the short trial does not establish long-game reliability or map independence.
The launcher accepts up to 18 workers. Launch delay is configurable from
0–60 seconds, default seven; worker default remains one.

Six-worker capacity check (October 17): all six completed 20 turns with
`turn_limit` in 120.17, 90.17, 112.17, 121.17, 109.16, and 112.19 seconds.
Results: `batches/parallel-test-20261017-105908`. The in-game CPU snapshot
was 18%; available RAM snapshots were approximately 3.45–3.58 GiB. Startup
CPU telemetry was unavailable. These are snapshots, not peak measurements.
The launcher accepts six workers; default remains one. Long-game and
overnight reliability remain unvalidated by this short capacity check.

Five-worker capacity check (October 17): all five completed 20 turns with
`turn_limit` in 113.26, 126.18, 136.22, 113.15, and 117.17 seconds. Results:
`batches/parallel-test-20261017-105306`. CPU snapshots during the run were
13–32%, with approximately 3.5–3.7 GiB free RAM. These are snapshots, not
peak measurements. The launcher now accepts five workers; the default is one.
This short check does not establish overnight reliability.

Four-worker capacity check (October 17): all four completed 20 turns with
`turn_limit` in 107.15, 116.16, 96.15, and 103.17 seconds. Results:
`batches/parallel-test-20261017-104937`. CPU snapshots were 14–26%, with
about 4.0–4.2 GiB free RAM during the trial (4.6 GiB before launch).
The launcher accepts up to four workers; default remains one. This validates
short-run capacity under that workload, not overnight controller reliability.

The October 17 screen-recognition repair is now the default candidate:
`dist-screenfixed-final/Civ Auto Player.exe`. It recognizes all 193 saved
screen-recognition failures from the overnight batch. See
`SCREEN_FIX_20261017.md` for categories, regression coverage, and live-check scope.
`-MaxHours 12` can explicitly cap a batch's elapsed duration.

Three-worker capacity check (October 17): `-Workers 3 -Turns 20` completed
all three games with `turn_limit`, in 121.29, 118.29, and 143.36 seconds.
Results: `batches/parallel-test-20261017-104448`. CPU snapshots were 11–21%
and free memory remained about 0.94–1.13 GiB while the games ran. These are
snapshots, not peak measurements. The launcher now accepts up to three workers;
the default remains one. This early-game trial does not establish long-game
reliability or map independence.

`Start Parallel Test.ps1 -Workers 2` launches two isolated, rules-only games, each capped
at 20 turns and ten minutes. `Stop Parallel Test.ps1` requests a clean stop for
all parallel test workers. The normal Start/Stop Autoplay scripts still manage
the original foreground collection batch.

For a longer two-game trial, run
`& '.\Start Parallel Test.ps1' -Workers 2 -Turns 300 -MaxSeconds 10800 -StallSeconds 600`.
Each worker still attempts one game only; this does not enable repeated games.
To attempt ten games total with two concurrent workers, use
`& '.\Start Parallel Test.ps1' -Workers 2 -GamesPerWorker 5 -Turns 300 -MaxSeconds 10800 -StallSeconds 600`.
Each worker proceeds through five attempts, including unknown exits and technical
failures. Failures get a 60-second cooldown and do not count as wins/losses.
The cap is ten attempts, not a guarantee of ten completed trials. Each worker
has a 16-hour total cap and each game has a three-hour cap. Stop files and F12
still end work early. The default `GamesPerWorker` remains one.

The default worker count is now one. `-DosboxCycles 10000` writes a private
fixed-cycle configuration, replacing `cycles=max`. This should lower emulator
CPU work; wattage has not been measured. Global DOSBox and Windows power
settings are unchanged. Use `-Workers 2` explicitly to request two games.
These reduced-load settings were configured without launching a game.
The October 16 longer trial is in `batches/parallel-test-20261016-174035`;
the original foreground batch was cleanly stopped before it launched.

The preceding candidate executable was `dist-screenchecked/Civ Auto Player.exe`.
See `SCREEN_VALIDATION.md` for repeatable replay checks and a completed
50-turn reduced-load validation. The default is still one worker; longer or
parallel runs have not been validated by that single-game result.
It also waits through the observed dimmed/black/map transition without input.
See `INVESTIGATION-20261016.md` for the crowded-map recognition fix, removal of
blind fullscreen fallback input, and additional per-episode diagnostic evidence.
The preceding startup candidate was `dist-parallel-startup/Civ Auto Player.exe`.
It includes the menu fix from `dist-parallel-fixed` plus longer hardware-menu
startup delays, after early keys selected an unsupported graphics mode in one
attempt. The ten-attempt collection batch is `batches/parallel-test-20261016-180937`.
The original pilot used `dist-parallel/Civ Auto Player.exe`. The batch flag
`--background-window` selects SDL's `windib` driver, surface rendering, window
keyboard/mouse messages, and client-only PrintWindow capture. It never falls
back to desktop input or desktop screenshots. This experimental mode continues
while other windows are foreground; clicking away does not pause it. F12 is
still a global stop, and each worker also has its own STOP file.

Each worker has a private copy of the game directory, DOSBox process, bot
process, configuration, output directory and status file. Processes close only
their own game. Launches are staggered seven seconds: simultaneous launches
produced matching starting states, because the bot seed does not seed Civ's
world generator. Staggering produced distinct observed initial positions; it
does not guarantee unique maps for all future runs.

On October 16, 2026, the two-shell marker isolation test passed, including
hidden-window capture. The first simultaneous two-game test completed 20 turns
per worker in approximately 84 seconds, but matching starts mean those games
must not be treated as independent training evidence. Its artifacts are in
`batches/parallel-test-20261016-173449`. A staggered repeat is recorded under
`batches/parallel-test-20261016-173635`.
Both staggered workers completed 20 turns without recorded control errors,
in 122 and 102 seconds respectively. Initial Settler coordinates differed:
(36,21) and (27,20). The test workers then stopped automatically. The complete
automated regression suite passed 126 tests.

These short tests validate startup and early control, not long-game stability,
strategy improvement, ten-instance capacity, or a measured throughput gain.
There is no automatic model training or promotion. Reserve these pilot runs
for controller diagnostics rather than strategy evaluation.

The first long trial's worker 1 stalled in a production dialog after 113
observed turns. A partly unreadable first row hid the menu title from the
parser, and generic popup handling repeatedly sent Enter. The fixed candidate
searches above missing rows for the title and stops if production rows exist
without a readable title. The captured frame is a regression fixture; all 128
tests pass. The worker was deliberately stopped (not classified as a defeat),
and its records and manual recovery attempt are preserved. Worker 2 continued
on the original executable. `-Workers 1` launches a replacement only; it does
not stop or manage any other running game.

Reference for the SDL driver setting:
https://www.libsdl.org/release/SDL-1.2.15/docs/html/sdlenvvars.html
