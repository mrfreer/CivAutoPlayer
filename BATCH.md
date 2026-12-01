# Batch trials

## Long autoplay session

`Start Autoplay.ps1` starts/resumes `batches/autoplay-20261016` with the rules
engine: up to 100 attempts, 300 turns per attempt, and 168 total elapsed hours.
`Stop Autoplay.ps1` requests a clean stop and prevents the next game from
starting. Progress is saved in that folder's `PROGRESS.md` and `batch.json`.
Individual episodes retain decisions and outcome labels for later analysis.

This session uses `--continue-on-failure`: technical failures get a 60-second
cooldown, then a new game within the attempt/time limits. Normal defeats and
turn horizons restart directly. Unknown exits stay unknown; they are not
automatically converted to losses. This differs from the default three-failure
breaker, which remains in effect for batches without that flag.

`--keep-awake` makes an execution-scoped Windows request to prevent idle sleep
and display timeout; it releases that request when the supervisor exits. It
does not change your saved power settings, prevent manually locking Windows,
or override lid-close behavior. Keep the laptop plugged in, awake/unlocked,
with its lid open and ventilation clear. DOSBox still needs foreground focus.

No model requests, weight training, automatic memory rebuilds, or claims of
improvement are made in this data-collection session. The previous Gemma pilot
fell back to rules on every production request. This collection baseline is
recorded separately from the memory pilot. Use a separate batch directory for
model experiments. A turn-limited trial is not necessarily a complete Civ game.

Initial live check (October 15, 2026): five rules-only trials at three turns
each completed with five fresh starts and no failed attempts. Results:
`batches/reset-pilot/report.md`. This validates startup/reset plumbing only.
The first longer pilot (`batches/overnight-pilot`) exposed a diplomacy
acknowledgement detection bug and long CPU inference waits. Its two attempts
are preserved. The updated pilot uses `batches/overnight-responsive`, five
300-turn trials, and `gemma3:12b` on CPU with the bounded model budget below.
Its results are pending; it is not a completed-game benchmark.

The responsive pilot later stopped after three `diplomacy_unknown` failures,
at 113, 168, and 235 completed turns. The saved menus exposed two more
diplomatic font variants. Those fixtures now pass; the rebuilt pilot is
`batches/overnight-fontfix`. Prior recordings remain preserved and excluded
from gameplay aggregates as technical failures.

The font-fix batch also stopped: one game exit, one government-menu stall,
and one diplomacy recognition failure. The government fixture exposed UI
label variants and status-panel interference; those are covered by tests.
Diplomacy now waits briefly for partially painted menus, and unknown-menu
screenshots save the exact rejected frame instead of a later recapture.
Game exits get a screenshot and a second title check; their cause is still
unverified. `batches/validation-menu-timing` is a single 300-turn validation
attempt, with no automatic retry cycle. It is not an unattended-readiness claim.

`batch.py` creates a fresh, dedicated DOSBox process for each attempt. It never
attaches to or closes an existing game window. Keep the batch game in the
foreground, leave Windows awake and unlocked, and keep the laptop plugged in.
Switching windows pauses the bot. The runner does not change Windows power settings.

From this project in PowerShell (after rebuilding the bot):

```powershell
& 'C:\Users\David\AppData\Local\Programs\Python\Python313\python.exe' batch.py --output batches\pilot --bot 'dist\Civ Auto Player.exe' --games 5 --turns 20
```

This is a short reset/recovery pilot, **not five complete games**. A trial counts
when it reaches the declared turn horizon or an observed defeat. A technical
failure never counts as a completed trial, a defeat, or a win. Victory detection
is not implemented; unknown game endings remain technical failures for review.

For longer local-model trials, use a new output directory:

```powershell
& 'C:\Users\David\AppData\Local\Programs\Python\Python313\python.exe' batch.py --output batches\overnight --bot 'dist\Civ Auto Player.exe' --games 5 --turns 300 --brain gemma3:12b --brain-cpu --max-attempts 15
```

CPU mode avoids the observed CUDA initialization crash and can be slower.
Model choices now have a 20-second default request budget and an 80-token
response limit. Slow/failed requests fall back to rules; two consecutive
failures start a five-minute rules-only cooldown. `status.json` reports
`thinking` during a model request. The bot accepts `--brain-timeout` to change
the budget for direct runs. The batch uses the default.
The rules-only pilot checks resets without spending time waiting on the model.
Do not compare its strategy directly with model runs as evidence of improvement.

Each attempt has a unique directory containing `bot.log`, `bot-error.log`,
`dosbox.log`, `status.json`, `result.json`, and its own `episodes` recordings.
`batch.json` records overall progress. Turn-horizon runs stay truncated in the
episode summaries. Training is not performed by running a batch.

Re-run the same command to resume. Settings must match; targets/attempt limits
may be increased. An OS lock prevents concurrent supervisors for one directory.
Interrupted attempts are preserved, never overwritten. Three consecutive
technical failures stop the batch with `needs_attention`; fix the cause before
starting another batch directory. Default limits: ten minutes with no year
progress (foreground pauses excluded), three hours wall time per attempt,
fifteen attempts total. A long pause can therefore hit the wall limit.

To stop, hold F12 in the game, press Ctrl+C in the runner console, or create
`STOP` in the batch output directory. A file stop is checked even while paused.
Delete `STOP` before resuming. Watchdog termination first requests a clean bot
stop, then terminates only its own child processes if necessary. If Windows
or the supervisor is forcibly killed, a batch window may remain; close that
window before resuming. Do not run another bot against a batch-owned window.

The generated DOSBox config copies the existing configuration but replaces its
autoexec with the configured game mount and `civ` command. It does not alter
the installed config or original game files. The bot seed controls its own
tie-breaking, not Civ map generation. A hundred trials in a week is a target,
not a measured throughput claim.
