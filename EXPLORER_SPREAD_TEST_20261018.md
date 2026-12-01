# Explorer assignment test — October 18, 2026

Run: `batches/parallel-test-20261018-090953`, one game using
`dist-exploration-spread/Civ Auto Player.exe`. Intended limit: 150 turns or
600 seconds. Actual result: 32 completed turns, 196.29 seconds, stopped on
the existing `government_highlight_unknown` control failure. This was not
a completed full game or a complete acceptance pass. No automatic replacement
game or twelve-worker collection was started; one attempt was authorized.

## Did explorers spread out?

Yes, in this short run. Rome was at (49,19). At recorded turn 28 scout #1
was at (47,9), north of the city; scout #2 was still at (49,19), choosing the
southern frontier (50,21). By recorded observation 33, their positions were
(46,11) and (50,21), respectively. Observation indices include the last
partially processed turn; the result file's completed-turn count is 32.

The log contains 23 frontier orders from two explorers. In the two turns
with orders logged for both scouts, their final targets were distinct and
more than three tiles apart. These are only two paired observations, not
evidence of a sustained success rate. The policy allows shared corridors
or the sole reachable frontier, rather than enforcing fixed compass sectors.

The independent visible-map observer collected five qualified samples,
whose union grew from 9 to 65 terrain tiles. This is sampled visible coverage,
not an exact newly revealed area count. There were four rejected moves.
Different maps, durations and observation coverage mean these figures should
not be compared directly with the prior 129-turn test as an improvement ratio.

## Assessment

Separate assignments were exercised and produced the intended north/south
behavior. The government-menu blocker prevented longer validation. Resolve
that blocker before a longer or large parallel test. Stalled-destination
cooldowns remain a separate routing improvement; this assignment test does
not establish better win rates or freedom from movement loops.

Evidence: original episode events/logs, plus
`build/exploration-spread-live-observations.jsonl` and
`build/exploration-spread-live-evaluation.json`. Evaluation script:
`build/evaluate_explorer_assignments.py`. The observer exited after the
test game's window closed.
