# Parallel-run stalls and unexpected exits

Inspected collection: `batches/parallel-test-20261016-180937`.

## Confirmed current stall

Worker 1 attempt 4 stopped progressing at observed turn 204. Its heartbeat
continued and its input trace repeatedly contained Escape. Its captured screen
was an ordinary map at 180 AD, with Settlers selected and many unit icons in
the lower side panel. The detector counted 145 grey samples, below its strict
requirement of more than 150. Consequently it treated the map as a fullscreen
page and repeatedly used its generic dismissal keys. The displayed year also
explains why the logged year (160 AD) was behind: map recognition failed before
the next year could be recorded.

Captured evidence: `tests/fixtures/crowded_map.png`. The old detector rejects
this frame; the corrected detector accepts it and reads the selected Settlers.
It permits the crowded-panel case only when sufficient grey remains and the
unit text is valid. Existing popup handling remains in place.

## Unexpected exits: strong lead, not a confirmed cause

Worker 1 attempt 2 and worker 2 attempts 3, 4 and 5 ended at DOS prompts.
Their input traces end with repeated Escape/Enter sequences, followed by Space
and Escape. The former generic fullscreen handler used exactly that pattern.
These observations implicate fallback input, but neither establish the exact
screen before the exit nor prove that every exit was controller-induced.
They remain unknown outcomes unless independently confirmed by the user.
The earlier user-confirmed loss in a different batch is unchanged.

Worker 2 attempts 1 and 2 were watchdog stalls. The current investigation does
not recover their missing pre-stall images and cannot prove they have the same
root cause. Their original process results and raw recordings are preserved.

## Changes

- Recognise a map with a crowded unit panel using valid unit text.
- Remove blind Escape/Enter/Space/random-key sequences for unknown fullscreen
  displays. Save a diagnostic and stop instead. Identified city and bordered
  pages may receive one Escape, followed by fresh screen inspection.
- Keep screenshots and reports in each episode's diagnostic folder so parallel
  workers cannot overwrite each other's files.
- Keep up to 20 recent sampled frames and save them when Civ exits, alongside
  the final DOS prompt. Sampling is at most twice per second.
- Preserve the original collection and stop its stuck fourth worker-1 attempt.
  The last planned attempt uses the rebuilt recovery candidate in a new batch.

Validation: 131 automated tests pass, including the actual crowded-panel frame,
no-input-on-unknown-screen behavior, and bounded recent-screen capture. This
establishes regression coverage; it does not demonstrate long-run reliability
or resolve the cause of every historical exit.

The final remaining attempt is running under
`batches/parallel-test-20261016-200007/worker-1/trials` using
`dist-parallel-recovery/Civ Auto Player.exe`. It reached the map and advanced
to 3980 BC. This is startup verification, not a completed long-run result.

That attempt then safely stopped on a dimmed map at 3980 BC. The panel and
unit text were readable but the background greys were approximately half
brightness, so the normal-palette detector rejected them. The new fade candidate
recognises a dark panel plus valid unit text and waits without sending input.
The wait is capped at five seconds. Unknown unrelated screens still stop input.
The actual dimmed frame and a timeout regression are covered; 133 tests pass.
Live testing showed that this fade passes through a completely black frame.
The wait now remains active through that frame until the normal map returns,
within the same five-second limit. All 134 tests pass, including the complete
dimmed/black/normal sequence. The rebuilt executable is
`dist-parallel-fade/Civ Auto Player.exe`; validation run
`batches/parallel-test-20261016-200535/worker-1/trials` encountered the fade,
waited, resumed, and advanced past turn 11 with a Militia exploring. This is
live verification of this transition, not proof of long-run reliability.
