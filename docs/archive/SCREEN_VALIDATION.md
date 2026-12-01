# Repeatable screen-handling validation

**Final bounded validation passed:** 50 completed turns in 252 seconds, one
worker at fixed 10,000 DOSBox cycles, with zero recorded control/decode errors
or unknown-screen stops. It continued through discovery newspapers, Monarchy,
and a correctly answered quiz plus its success acknowledgement, then stopped
automatically at the declared horizon. No long batch was started afterward.

Evidence: `benchmarks/screen-replay-20261016/report.json` (24 replay cases),
`live-validation.json` in that directory, and
`batches/parallel-test-20261016-214407/worker-1/trials/attempt-0001/result.json`.
The complete automated suite passes 143 tests. This validates the captured
cases and one 50-turn game; it does not establish multi-hour or parallel
reliability, nor strategy improvement or model learning.

The turn-seven reduced-load failure was a normal discovery newspaper with an
explicit "Press any key to continue" prompt. It was not a defeat or a machine
shutdown. The controller now recognises that instruction and sends one Space,
then observes the next screen. Two unanswered attempts at the same page are
the limit; it stops rather than looping or guessing a confirmation.

## Offline checks

Run `python screen_replay.py --output benchmarks/screen-replay-20261016/report.json`.
The audit checks 22 saved fixtures and two generated negative/control cases.
It covers normal/crowded maps, a dimmed map, the actual newspaper failure,
diplomacy fonts and acknowledgement, government dialogs, and build menus.
Black frames receive a bounded no-input wait, never a dismissal key.
A saved raw window screenshot with a title bar is rejected as invalid capture
dimensions; the live backend supplies client pixels only.

The audit also found that a uniformly coloured screen passed the old bordered
page heuristic. A bordered page now needs two substantial edge colours.

`python -m unittest test_screen_replay test_recovery test_menus test_government -q`
checks controller actions, bounded acknowledgement retries, dimmed-to-black-to-map
waiting, and existing menu protections. The full regression suite passes 139 tests.
Static replay is not equivalent to a long game or full emulator replay.

The first live validation acknowledged the newspaper, then stopped on an idle
dimmed map with no unit selected. The additional fixture exposes why requiring
valid unit text for fades was wrong. Fade recognition now uses the cyan header,
grey panel and its border. It waits at most five seconds on fades or completely
black frames, and routes other recognised screens normally. The expanded full
suite passes 140 tests.

The second live run stopped on an incompletely painted newspaper before its
text and prompt appeared. Unknown fullscreen frames now receive a three-second
observation window without input. Pixel changes do not reset the timer. A
recognised completed page clears the wait and follows its explicit handler;
persistently unknown pages still stop. The real partial page and its transition
to a completed newspaper are covered. All 141 tests and 22 replay cases pass.

The next validation reached 47 observed turns (46 completed) and answered the
Railroad quiz correctly, then stopped on the positive quiz-result page. Its blue
"Congratulations"/"worthiness" result is now explicitly acknowledged, with a
negative test ensuring visible quiz options alone do not trigger that handler.
The full suite passes 142 tests; the expanded replay corpus passes 23 cases.
The failed runs remain preserved rather than counted as completed validations.

A further validation reached Monarchy, then stopped on the cabinet newspaper,
which has no written continue prompt. Newspaper recognition now checks the
shared EXTRA/wing artwork signature, both masthead rules, and painted story
text. It recognises discovery and government variants while rejecting an
unfinished blank page or an image with its masthead removed. It is an explicit
informational-page handler, not the former generic confirmation fallback.
Current automated results: 143 tests and 24 replay cases pass.

## Live check

Build `dist-screenchecked/Civ Auto Player.exe`, then run:

```powershell
& '.\Start Parallel Test.ps1' -Workers 1 -GamesPerWorker 1 -Turns 50 -MaxSeconds 1800 -StallSeconds 120 -DosboxCycles 10000
```

Pass criterion: the result has reason `turn_limit`, at least 50 completed turns,
and no control/decode errors. Verify from logs/events that a newspaper prompt
was acknowledged and gameplay continued. A stop on another unknown screen is
a failed validation, even when opening turns worked. Preserve its screenshot
as a new case; do not declare the controller reliable or automatically begin
a long collection batch. This test uses one emulator and fixed cycles to keep
the reduced CPU budget requested by David.
