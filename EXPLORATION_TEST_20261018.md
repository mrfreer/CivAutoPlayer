# Live exploration test — October 18, 2026

Run: `batches/parallel-test-20261018-085441`, one game on
`dist-exploration/Civ Auto Player.exe`, 8:54–9:04 a.m. local.

The test reached 129 completed turns and stopped at the configured ten-minute
wall limit (601.24 seconds), before the optional 150-turn horizon. It did not
finish a full game. The runner labels `wall_limit` as a technical interruption;
the log's F12 message is the supervisor's stop mechanism, not evidence that
the human cancelled. The government change succeeded. DOSBox closed after
the limit; the read-only observer also exited.

## Evidence

- Two explorers issued 145 logged orders, all aimed at unknown frontiers.
- A separate read-only observer took 26 qualified visible-map samples.
  Their accumulated union grew from 19 to 259 recognized terrain tiles.
  This is sampled visible coverage, not an exact count of newly revealed
  tiles or a controlled comparison against the old planner.
- Explorer positions and frontier targets moved into new northern and
  southern areas. The accumulated-map branch was exercised beyond the
  immediate viewport.
- The movement guard recorded 44 rejected moves. Basic frontier priority
  worked, but movement efficiency is not solved.
- Several targets were repeatedly selected: (17,30) received 36 orders,
  (8,22) 23, and (3,7) 14. Repeated target orders can include valid route
  steps; they are not all failed moves. The long repeated approaches and
  rejected moves justify a destination-level progress budget/cooldown.
- Explorers sometimes chose the same frontier. Assignment coordination
  remains a potential improvement.

## Assessment

The new exploration behavior works in live play: it chooses actual frontiers
and travels into new areas. This run does not prove more exploration per turn
than the previous build, better win rates, or freedom from loops. Before
scaling, evaluate temporary cooldowns for stalled destinations and separate
frontier assignments for multiple explorers. General menu-recognition issues
from earlier trials also remain unresolved.

Raw measurements: `build/exploration-live-observations.jsonl` and
`build/exploration-live-evaluation.json`. The observer
`build/observe_exploration.py` captures the test game's client pixels and
reads unit positions to align samples; it sends no game input. Original
episode events, logs and summaries remain in the run directory.
